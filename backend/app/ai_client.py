"""AI provider integration with strict JSON validation and offline fallback.

All AI output passes through deterministic scoring and RAG grounding before it
can reach the client: invented years, organizations, metrics or skills are
rejected, and ``improved_resume`` is assembled from grounded bullet rewrites.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import uuid
from typing import Any, Mapping

from app.config import settings
from app.rag import (
    ResumeFacts,
    chunk_jd,
    chunk_resume,
    retrieve_evidence,
    verify_grounding,
)
from app.schemas import AnalysisResult, KeywordGap, ResumeSections, Subscores, Suggestion
from app.scoring import (
    DeterministicAnalysis,
    _BULLET_PREFIX_RE,
    build_improved_resume,
    compute_scores,
    rewritable_lines,
    term_in_text,
)
from app.text_cleaning import sanitize_extracted_text

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are a meticulous ATS resume optimizer and career coach.
Return ONLY a single valid JSON object (no markdown fences, no commentary) with exactly these keys:
{
  "ats_score": <number 0-100>,
  "subscores": {"keyword_match": <0-100>, "impact": <0-100>, "format": <0-100>, "clarity": <0-100>},
  "keyword_gaps": [{"keyword": "<JD term>", "importance": <0.0-1.0>, "category": "technical|tool|domain|role|soft|keyword", "in_resume": false}],
  "matched_keywords": ["<JD term present in resume>"],
  "suggestions": [{"id": "sug-1", "section": "<section name>", "original": "<exact existing resume bullet>", "rewritten": "<improved bullet>", "rationale": "<short reason>"}],
  "improved_resume": "<full improved resume text>"
}

WHICH LINES TO REWRITE:
- ONLY rewrite work/impact bullets from EXPERIENCE, PROJECTS, SUMMARY, and actionable SKILLS lines.
- NEVER rewrite EDUCATION degrees, universities, dates, LANGUAGES/proficiency lines, contact details, section headings, or job-title/date headers.

REWRITE QUALITY BAR:
- Produce 3 to 6 genuinely distinct, recruiter-grade, ATS-ready bullet rewrites, not one per line.
- Lead with varied, strong action verbs (e.g. Built, Engineered, Designed, Delivered, Optimized, Led, Streamlined); tighten wordy or passive phrasing and cut filler ("responsible for", "worked on", "helped with", "successfully", "various").
- Align naturally with the job description only where the resume already supports it. NEVER append the same mechanical suffix (such as ", leveraging AI.") to multiple bullets.
- Every "original" must be copied verbatim from the resume without the leading bullet marker.

STRICT ANTI-HALLUCINATION RULES:
- NEVER invent company names, organizations, schools, job titles, dates, years, percentages, metrics, or skills.
- A rewritten bullet may only add technical skills that already appear in the resume (or in the JD AND supported by retrieved evidence).
- Keep every real metric, company, title and date from the original bullet unchanged."""

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.S | re.I)
_VALID_CATEGORIES = {"technical", "tool", "domain", "role", "soft", "keyword"}
_ROBOTIC_SUFFIX_RE = re.compile(r",\s*(?:leveraging|using)\s+[A-Za-z0-9+#./\- ]{1,40}\.\s*$", re.I)


def _extract_json(text: str) -> dict[str, Any]:
    cleaned = (text or "").strip()
    fence = _JSON_FENCE_RE.search(cleaned)
    if fence:
        cleaned = fence.group(1).strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("AI response did not contain a JSON object")
        data = json.loads(cleaned[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("AI response JSON must be an object")
    return data


def _valid_number(value: Any, lo: float, hi: float, default: float) -> float:
    """Accept only finite in-range numbers; otherwise fall back to ``default``."""
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    if num != num or num < lo or num > hi:  # NaN or out of range
        return default
    return round(num, 1)


_WEAK_OPENING_RE = re.compile(
    r"^\s*(?:i\s+)?(?:was\s+)?(?:responsible\s+for|worked\s+on|worked\s+with|"
    r"helped\s+(?:with|to)|assisted\s+(?:in|with)|involved\s+in|participated\s+in|"
    r"tasked\s+with|duties\s+included|in\s+charge\s+of|handled|made|did)\b\s*",
    re.I,
)
_STRONG_VERBS = {
    "experience": ("Developed", "Engineered", "Built", "Delivered", "Optimized", "Led", "Streamlined", "Implemented"),
    "projects": ("Built", "Designed", "Implemented", "Created", "Developed"),
    "summary": ("Delivered", "Engineered", "Spearheaded", "Built"),
    "skills": ("Applied", "Implemented", "Built", "Used"),
}
_GERUND_TO_PAST = {
    "accelerating": "Accelerated", "analyzing": "Analyzed", "automating": "Automated",
    "building": "Built", "collaborating": "Collaborated", "conducting": "Conducted",
    "configuring": "Configured", "coordinating": "Coordinated", "creating": "Created",
    "delivering": "Delivered", "deploying": "Deployed", "designing": "Designed",
    "developing": "Developed", "documenting": "Documented", "enhancing": "Enhanced",
    "establishing": "Established", "executing": "Executed", "expanding": "Expanded",
    "extracting": "Extracted", "generating": "Generated", "improving": "Improved",
    "implementing": "Implemented", "increasing": "Increased", "integrating": "Integrated",
    "launching": "Launched", "leading": "Led", "maintaining": "Maintained",
    "managing": "Managed", "mentoring": "Mentored", "migrating": "Migrated",
    "monitoring": "Monitored", "negotiating": "Negotiated", "optimizing": "Optimized",
    "planning": "Planned", "presenting": "Presented", "producing": "Produced",
    "prototyping": "Prototyped", "reducing": "Reduced", "refactoring": "Refactored",
    "researching": "Researched", "resolving": "Resolved", "reviewing": "Reviewed",
    "scaling": "Scaled", "securing": "Secured", "simplifying": "Simplified",
    "streamlining": "Streamlined", "structuring": "Structured", "supporting": "Supported",
    "testing": "Tested", "training": "Trained", "unifying": "Unified",
    "upgrading": "Upgraded", "validating": "Validated", "writing": "Wrote",
}
_FILLER_PATTERNS = (
    (re.compile(r"\bin order to\b", re.I), "to"),
    (re.compile(r"\bdue to the fact that\b", re.I), "because"),
    (re.compile(r"\bwith the aim of\b", re.I), "to"),
    (re.compile(r"\bfor the purpose of\b", re.I), "for"),
    (re.compile(r"\ba (?:variety|number|range) of\b", re.I), "multiple"),
    (re.compile(r"\b(?:successfully|basically|actually|very|really|quite)\s+", re.I), ""),
    (re.compile(r"\s*(?:,?\s*etc\.?)\s*", re.I), ""),
)


def _polish_bullet(original: str, section: str, index: int = 0) -> tuple[str, set[str]]:
    """Improve verb choice and phrasing using only facts already in the bullet."""
    text = _BULLET_PREFIX_RE.sub("", original.strip()).strip()
    changes: set[str] = set()
    verbs = _STRONG_VERBS.get((section or "").lower(), _STRONG_VERBS["experience"])
    strong_verb = verbs[index % len(verbs)]

    match = _WEAK_OPENING_RE.match(text)
    if match:
        remainder = text[match.end() :].lstrip(" ,:-")
        first_word, _sep, tail = remainder.partition(" ")
        gerund_verb = _GERUND_TO_PAST.get(first_word.lower().rstrip(",:;"))
        if gerund_verb and tail:
            text = f"{gerund_verb} {tail}".strip()
        elif remainder:
            text = f"{strong_verb} {remainder}".strip()
        changes.add("verb")
    else:
        first_word, _sep, tail = text.partition(" ")
        gerund_verb = _GERUND_TO_PAST.get(first_word.lower().rstrip(",:;"))
        if gerund_verb and tail:
            text = f"{gerund_verb} {tail}".strip()
            changes.add("verb")
        elif text[:1].islower():
            text = text[0].upper() + text[1:]
            changes.add("tighten")

    for pattern, replacement in _FILLER_PATTERNS:
        cleaned = pattern.sub(replacement, text)
        if cleaned != text:
            changes.add("filler")
            text = cleaned

    # Keep coordinated verbs parallel: "Maintained X and improving Y" -> "... and improved Y".
    past_verbs = {verb.lower() for verb in _GERUND_TO_PAST.values()}
    if text.split()[0].lower().strip(",:;") in past_verbs:
        text = re.sub(
            r"\b(and|then)\s+([A-Za-z]+ing)\b",
            lambda m: (
                f"{m.group(1)} {_GERUND_TO_PAST[m.group(2).lower()].lower()}"
                if m.group(2).lower() in _GERUND_TO_PAST
                else m.group(0)
            ),
            text,
            flags=re.I,
        )

    text = re.sub(r"\s+([,.;:])", r"\1", text)
    text = re.sub(r"\s{2,}", " ", text).strip().rstrip(" ,;")
    if text and not text.endswith((".", "!", "?")):
        text += "."
    if text != original.strip():
        changes.add("tighten")
    return text, changes


def _offline_rationale(changes: set[str]) -> str:
    parts: list[str] = []
    if "verb" in changes:
        parts.append("replaced weak phrasing with a direct action verb")
    if "filler" in changes:
        parts.append("removed filler wording")
    if not parts or ("tighten" in changes and "filler" in changes):
        parts.append("tightened phrasing")
    return ("; ".join(parts) or "improved clarity and ATS readability").capitalize() + "."


def _is_boilerplate_append(original: str, rewritten: str) -> bool:
    """Reject pure 'ORIGINAL, leveraging X.' suffix spam with no real improvement."""
    low = rewritten.strip().lower()
    if ", leveraging ai." in low or ", using ai." in low:
        return True
    match = _ROBOTIC_SUFFIX_RE.search(rewritten)
    if not match:
        return False
    stem = re.sub(r"[.\s]+$", "", original.strip()).lower()
    trimmed = _ROBOTIC_SUFFIX_RE.sub("", rewritten).rstrip(" .").lower()
    return trimmed == stem


def _offline_suggestions(
    resume: ResumeSections,
    jd_text: str,
    deterministic: DeterministicAnalysis,
) -> list[Suggestion]:
    """Build section-aware, RAG-grounded rewrites from eligible work/impact bullets."""
    facts = ResumeFacts.from_text(resume.raw_text)
    jd_terms = [kw.keyword for kw in deterministic.jd_keywords]
    corpus = chunk_resume(resume) + chunk_jd(jd_text)

    scored: list[tuple[float, Suggestion]] = []
    for index, (section, original) in enumerate(rewritable_lines(resume)[:16]):
        rewritten, changes = _polish_bullet(original, section, index)
        if not changes or rewritten == original or _is_boilerplate_append(original, rewritten):
            continue
        evidence = retrieve_evidence(original, corpus, top_k=3)
        check = verify_grounding(original, rewritten, facts, jd_terms, evidence)
        if not check.ok:
            continue
        priority = (2.0 if "verb" in changes else 0.0) + (0.5 if "filler" in changes else 0.0)
        if re.search(r"\d", rewritten):
            priority += 0.3
        scored.append(
            (
                priority,
                Suggestion(
                    id="sug-0",
                    section=section,
                    original=original,
                    rewritten=sanitize_extracted_text(rewritten, bullet_prefix=""),
                    rationale=_offline_rationale(changes),
                    grounded_in=[c.evidence_label() for c in evidence[:3]],
                    added_terms=check.added_terms,
                ),
            )
        )

    scored.sort(key=lambda pair: (-pair[0], pair[1].original))
    result: list[Suggestion] = []
    for _, suggestion in scored[:6]:
        suggestion.id = f"sug-{len(result) + 1}"
        result.append(suggestion)
    return result


def _call_gemini(prompt: str, model: str) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(
        api_key=settings.google_api_key,
        http_options=types.HttpOptions(timeout=settings.ai_timeout_seconds * 1000),
    )
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.2,
        ),
    )
    return response.text or ""


def _call_openai(prompt: str, model: str) -> str:
    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key, timeout=settings.ai_timeout_seconds)
    response = client.chat.completions.create(
        model=model,
        temperature=0.2,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
    )
    return response.choices[0].message.content or ""


def _request_ai(provider: str, prompt: str) -> dict[str, Any] | None:
    """Try the configured provider (with Gemini fallback model) and parse JSON."""
    call = _call_gemini if provider == "gemini" else _call_openai
    models = (
        [settings.gemini_model, settings.gemini_fallback_model]
        if provider == "gemini"
        else [settings.openai_model]
    )
    for model in models:
        try:
            raw = call(prompt, model)
            return _extract_json(raw)
        except Exception as exc:
            logger.exception("AI call failed (%s, model=%s): %s", provider, model, exc)
    logger.warning("No usable AI response from %s; using offline rewrite engine", provider)
    return None


def _merge_ai_result(
    payload: dict[str, Any],
    resume: ResumeSections,
    jd_text: str,
    deterministic: DeterministicAnalysis,
    analysis_id: str,
    engine: str,
) -> AnalysisResult | None:
    """Validate AI output against deterministic scoring and RAG grounding."""
    try:
        sub_raw = payload.get("subscores")
        sub_map = sub_raw if isinstance(sub_raw, Mapping) else {}
        subscores = Subscores(
            keyword_match=_valid_number(sub_map.get("keyword_match"), 0, 100, deterministic.subscores["keyword_match"]),
            impact=_valid_number(sub_map.get("impact"), 0, 100, deterministic.subscores["impact"]),
            format=_valid_number(sub_map.get("format"), 0, 100, deterministic.subscores["format"]),
            clarity=_valid_number(sub_map.get("clarity"), 0, 100, deterministic.subscores["clarity"]),
        )
        ats_score = _valid_number(payload.get("ats_score"), 0, 100, deterministic.ats_score)

        # Keyword gaps are always anchored to the deterministic JD extraction.
        gaps = list(deterministic.keyword_gaps)
        known_keywords = {kw.keyword.lower() for kw in deterministic.jd_keywords}
        raw_gaps = payload.get("keyword_gaps")
        if isinstance(raw_gaps, list):
            for item in raw_gaps[:30]:
                if not isinstance(item, Mapping):
                    continue
                keyword = str(item.get("keyword", "")).strip()
                if not keyword or keyword.lower() in known_keywords or term_in_text(keyword, resume.raw_text):
                    continue
                if not term_in_text(keyword, jd_text):
                    continue
                try:
                    raw_importance = float(item.get("importance", 0.5))
                    if raw_importance > 1.0:
                        raw_importance /= 100.0
                    gap = KeywordGap(
                        keyword=keyword[:120],
                        importance=round(min(1.0, max(0.0, raw_importance)), 3),
                        category=str(item.get("category", "keyword")).lower(),
                        in_resume=False,
                    )
                except (TypeError, ValueError):
                    continue
                gaps.append(gap)
                known_keywords.add(keyword.lower())
        gaps.sort(key=lambda g: (-g.importance, g.keyword.lower()))
        gaps = gaps[:30]

        matched = deterministic.matched_keywords
        raw_matched = payload.get("matched_keywords")
        if isinstance(raw_matched, list):
            extras = [
                str(kw).strip()
                for kw in raw_matched
                if isinstance(kw, str)
                and term_in_text(kw, resume.raw_text)
                and term_in_text(kw, jd_text)
                and str(kw).strip() not in matched
            ]
            matched = list(dict.fromkeys(matched + extras))[:40]

        # Validate AI suggestions against real resume lines and RAG grounding.
        facts = ResumeFacts.from_text(resume.raw_text)
        corpus = chunk_resume(resume) + chunk_jd(jd_text)
        jd_terms = [kw.keyword for kw in deterministic.jd_keywords]
        candidate_suggestions: list[Suggestion] = []
        eligible_lines = {text: section for section, text in rewritable_lines(resume)}
        rejected = 0
        raw_suggestions = payload.get("suggestions")
        if isinstance(raw_suggestions, list):
            for idx, item in enumerate(raw_suggestions[:10], start=1):
                if not isinstance(item, Mapping):
                    rejected += 1
                    continue
                original = sanitize_extracted_text(str(item.get("original", "")), bullet_prefix="")
                rewritten = sanitize_extracted_text(str(item.get("rewritten", "")), bullet_prefix="")
                if (
                    not original
                    or not rewritten
                    or original == rewritten
                    or original not in eligible_lines
                    or _is_boilerplate_append(original, rewritten)
                ):
                    rejected += 1
                    continue
                section = eligible_lines[original]
                evidence = retrieve_evidence(original + " " + rewritten, corpus, top_k=5)
                check = verify_grounding(original, rewritten, facts, jd_terms, evidence)
                if not check.ok:
                    rejected += 1
                    continue
                candidate_suggestions.append(
                    Suggestion(
                        id=str(item.get("id") or f"sug-{idx}")[:64],
                        section=section[:80],
                        original=original,
                        rewritten=rewritten,
                        rationale=sanitize_extracted_text(str(item.get("rationale", "")))[:1000],
                        grounded_in=check.grounded_in,
                        added_terms=check.added_terms,
                    )
                )
        logger.info(
            "%s suggestions: %d accepted, %d rejected (education/languages/grounding/quality)",
            engine,
            len(candidate_suggestions),
            rejected,
        )

        # Each candidate was already checked against evidence containing its added terms.
        suggestions = candidate_suggestions[:6]
        # Top up with grounded offline suggestions rather than discarding accepted AI ones.
        if len(suggestions) < 6:
            used_originals = {s.original for s in suggestions}
            for fallback in _offline_suggestions(resume, jd_text, deterministic):
                if fallback.original in used_originals or len(suggestions) >= 6:
                    continue
                fallback.id = f"sug-{len(suggestions) + 1}"
                suggestions.append(fallback)
                used_originals.add(fallback.original)

        replacements = {s.original: s.rewritten for s in suggestions}
        improved = build_improved_resume(resume, replacements)

        return AnalysisResult(
            analysis_id=analysis_id,
            ats_score=ats_score,
            subscores=subscores,
            keyword_gaps=gaps,
            matched_keywords=matched,
            suggestions=suggestions,
            improved_resume=improved,
            engine=engine,  # type: ignore[arg-type]
            resume_name=resume.filename,
        )
    except Exception as exc:
        logger.exception("AI payload validation failed: %s", exc)
        return None


def generate_analysis(resume_sections: ResumeSections, jd_text: str) -> AnalysisResult:
    """Produce a fully validated AnalysisResult using AI when available."""
    analysis_id = uuid.uuid4().hex
    deterministic = compute_scores(resume_sections, jd_text)
    provider = settings.ai_provider

    ai_payload: dict[str, Any] | None = None
    if provider in {"gemini", "openai"}:
        targets = "\n".join(
            f"[{section}] - {text}" for section, text in rewritable_lines(resume_sections)[:20]
        )
        prompt = (
            f"{_SYSTEM_PROMPT}\n\n"
            f"=== RESUME ({resume_sections.filename}) ===\n{resume_sections.raw_text[:12000]}\n\n"
            "=== ELIGIBLE REWRITE TARGETS (only these may be used as 'original') ===\n"
            f"{targets or '(none)'}\n\n"
            f"=== JOB DESCRIPTION ===\n{jd_text[:12000]}\n\n"
            "=== DETERMINISTIC ATS SIGNALS (use as guidance, do not contradict) ===\n"
            f"ats_score: {deterministic.ats_score}\n"
            f"subscores: {deterministic.subscores}\n"
            f"matched_keywords: {deterministic.matched_keywords}\n"
            f"keyword_gaps: {[g.keyword for g in deterministic.keyword_gaps[:20]]}\n"
        )
        ai_payload = _request_ai(provider, prompt)

    if ai_payload is not None:
        merged = _merge_ai_result(
            ai_payload, resume_sections, jd_text, deterministic, analysis_id, provider
        )
        if merged is not None:
            return merged
        logger.warning("AI payload rejected; using offline rewrite engine")

    return _offline_analysis(resume_sections, jd_text, deterministic, analysis_id)


def _offline_analysis(
    resume_sections: ResumeSections,
    jd_text: str,
    deterministic: DeterministicAnalysis,
    analysis_id: str,
) -> AnalysisResult:
    suggestions = _offline_suggestions(resume_sections, jd_text, deterministic)
    improved = build_improved_resume(resume_sections, {s.original: s.rewritten for s in suggestions})
    return AnalysisResult(
        analysis_id=analysis_id,
        ats_score=deterministic.ats_score,
        subscores=Subscores(**deterministic.subscores),
        keyword_gaps=deterministic.keyword_gaps,
        matched_keywords=deterministic.matched_keywords,
        suggestions=suggestions,
        improved_resume=improved,
        engine="offline-fallback",
        resume_name=resume_sections.filename,
    )


async def stream_suggestions(
    suggestions: Sequence[Suggestion],
):
    """Yield ``(index, id, token, first, meta)`` tuples word-by-word.

    ``meta`` carries ``section``, ``original`` and ``rewritten`` for the caller
    to include in SSE events (especially on the first token of each suggestion).
    """
    for index, suggestion in enumerate(suggestions):
        words = re.findall(r"\S+\s*", suggestion.rewritten) or [suggestion.rewritten]
        meta = {
            "section": suggestion.section,
            "original": suggestion.original,
            "rewritten": suggestion.rewritten,
        }
        for word_index, token in enumerate(words):
            yield index, suggestion.id, token, word_index == 0, meta
            await asyncio.sleep(0.004)
