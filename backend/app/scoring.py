"""Pure, deterministic ATS scoring and JD keyword extraction.

No I/O, no randomness, no global mutable state: given the same resume text and
job description, ``analyze_deterministic`` always returns the same result.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Mapping

from app.lexicon import ACTION_VERBS, JD_FILLER, SOFT_SKILLS, STOPWORDS, TECH_SKILLS
from app.schemas import KeywordGap, ResumeSections
from app.text_cleaning import sanitize_extracted_text

_WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9+#./&-]*")
_CAMEL_RE = re.compile(r"\b[a-z]*[A-Z][A-Za-z0-9+#.-]*\b")
_EXCLUDE = STOPWORDS | JD_FILLER | ACTION_VERBS
_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
_METRIC_RE = re.compile(r"(?:\b\d+(?:\.\d+)?\s*%|\$\s?\d[\d,.]*[kKmM]?|\b\d+(?:\.\d+)?\+?\b)")
_BULLET_PREFIX_RE = re.compile(r"^\s*(?:[-•*◦▪●‣]|\d{1,2}[.)]|[a-zA-Z][.)])\s+")
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE_RE = re.compile(r"(?:\+?\d[\d\s().-]{7,}\d)")
_LINKEDIN_RE = re.compile(r"linkedin\.com|github\.com", re.I)

# Only work/impact lines may be rewritten; education, languages and metadata are off-limits.
_REWRITABLE_SECTIONS = frozenset({"experience", "projects", "summary", "skills"})
_NON_REWRITABLE_LINE_RE = re.compile(
    r"\b(?:b\.?com|b\.?s\.?|b\.?a\.?|b\.?tech|m\.?s\.?|m\.?a\.?|m\.?tech|mba|phd|"
    r"bachelor|master|diploma|degree|university|college|institute|school|gpa|cgpa|"
    r"in progress|graduat(?:ed|ion)|proficiency|fluent|fluency|native|mother tongue|"
    r"languages?\s*:|coursework|semester|transcript)\b",
    re.I,
)
_CONTACT_LINE_RE = re.compile(r"@|linkedin\.com|github\.com|\+?\d[\d\s().-]{7,}\d", re.I)
_DATE_RANGE_RE = re.compile(
    r"\b(?:19|20)\d{2}\s*(?:-|–|—|to)\s*(?:present|current|(?:19|20)\d{2})\b", re.I
)
_HEADING_LIKE_RE = re.compile(
    r"^(?:education|academic background|languages?|experience|skills|projects|summary|"
    r"certifications?|awards?|interests?|profile|objective|contact)\s*:?\s*$",
    re.I,
)
_SKILL_CATEGORY_RE = re.compile(r"^[A-Za-z &/,-]{2,35}:\s*")
_YEAR_ONLY_RE = re.compile(r"^(?:(?:19|20)\d{2}|\d{1,2}/\d{1,2}/\d{2,4})\s*$")

_TOOL_HINTS = frozenset({"git", "docker", "kubernetes", "k8s", "aws", "azure", "gcp", "jenkins", "terraform", "jupyter", "postman", "jira", "figma", "tableau", "powerbi", "power bi", "looker", "excel"})

_REQUIRED_RE = re.compile(
    r"\b(required|requirements|must have|must-have|minimum qualifications|basic qualifications|"
    r"qualifications|what you.ll need|skills & experience|key skills|essential)\b",
    re.I,
)


@dataclass(frozen=True)
class JDKeyword:
    keyword: str
    importance: float
    category: str


@dataclass
class DeterministicAnalysis:
    ats_score: float
    subscores: dict[str, float]
    matched_keywords: list[str]
    keyword_gaps: list[KeywordGap]
    jd_keywords: list[JDKeyword] = field(default_factory=list)


def term_in_text(term: str, text: str) -> bool:
    """Case-insensitive whole-word/phrase match that handles C++, C#, node.js, etc."""
    if not term or not text:
        return False
    pattern = r"(?<![A-Za-z0-9+#])" + re.escape(term.strip().lower()) + r"(?![A-Za-z0-9+#])"
    return re.search(pattern, text.lower()) is not None


def _categorize(term: str) -> str:
    low = term.lower()
    if low in _TOOL_HINTS or any(hint in low for hint in ("git", "docker", "kube", "jenkins", "terraform")):
        return "tool"
    if low in TECH_SKILLS or any(p in low for p in TECH_SKILLS if len(p) >= 4 and " " in p):
        return "technical"
    if low in SOFT_SKILLS:
        return "soft"
    if " " in low:
        return "domain"
    return "keyword"


def _clean_words(text: str) -> list[str]:
    words: list[str] = []
    for raw in _WORD_RE.findall(text or ""):
        cleaned = raw.strip(".,;:()[]{}!?\"'/-&").lower()
        if cleaned:
            words.append(cleaned)
    return words


def _original_form(term: str, text: str) -> str:
    pattern = r"(?<![A-Za-z0-9+#])" + re.escape(term) + r"(?![A-Za-z0-9+#])"
    match = re.search(pattern, text, re.I)
    return match.group(0) if match else term


def extract_jd_keywords(jd_text: str, limit: int = 40) -> list[JDKeyword]:
    """Extract weighted, concrete keywords and phrases from a job description."""
    text = (jd_text or "").strip()
    if not text:
        return []

    lower = text.lower()
    required_match = _REQUIRED_RE.search(lower)
    required_end = required_match.end() + 500 if required_match else 0
    required_slice = lower[:required_end] if required_match else ""

    scores: dict[str, float] = {}
    original_forms: dict[str, str] = {}

    def add(term: str, weight: float, required_bonus: bool = True) -> None:
        term = term.strip().lower()
        if not term:
            return
        if required_bonus and term in required_slice:
            weight *= 1.35
        scores[term] = max(scores.get(term, 0.0), weight)
        original_forms.setdefault(term, _original_form(term, text))

    # 1. Known multi-word technical / soft-skill phrases (highest precision).
    known_phrases = sorted(
        (p for p in TECH_SKILLS | SOFT_SKILLS if " " in p),
        key=len,
        reverse=True,
    )
    for phrase in known_phrases:
        matches = len(re.findall(r"(?<![A-Za-z0-9+#])" + re.escape(phrase) + r"(?![A-Za-z0-9+#])", lower))
        if matches:
            add(phrase, (1 + math.log(matches)) * 2.5)

    # 2. Single-token technical skills from the lexicon.
    for skill in TECH_SKILLS | SOFT_SKILLS:
        if " " in skill:
            continue
        matches = len(re.findall(r"(?<![A-Za-z0-9+#])" + re.escape(skill) + r"(?![A-Za-z0-9+#])", lower))
        if matches:
            add(skill, (1 + math.log(matches)) * 2.2)

    # 3. Acronyms, CamelCase names and +/# tokens (e.g. dbt, Kubernetes, C++, CI/CD).
    for raw in _WORD_RE.findall(text):
        token = raw.strip(".,;:()[]{}!?\"'")
        low = token.lower()
        if not token or low in _EXCLUDE or len(low) < 2 or low.isdigit():
            continue
        is_specific = (
            any(c.isupper() for c in token[1:])
            or any(c in token for c in "+#")
            or (token.isupper() and len(token) <= 6)
        )
        if is_specific and any(c.isalpha() for c in token):
            add(low, 1.9)

    # 4. Concrete 2-word noun phrases anchored by a known skill/soft-skill token.
    words = _clean_words(text)
    for left, right in zip(words, words[1:]):
        if left in _EXCLUDE or right in _EXCLUDE or len(left) < 2 or len(right) < 2:
            continue
        if not (left in TECH_SKILLS or right in TECH_SKILLS or left in SOFT_SKILLS or right in SOFT_SKILLS):
            continue
        phrase = f"{left} {right}"
        if phrase in scores:
            continue
        matches = len(re.findall(r"(?<![A-Za-z0-9+#])" + re.escape(phrase) + r"(?![A-Za-z0-9+#])", lower))
        if matches:
            add(phrase, (1 + math.log(matches)) * 1.4)

    if not scores:
        return []

    max_score = max(scores.values())
    keywords = [
        JDKeyword(
            keyword=original_forms.get(term, term),
            importance=round(0.15 + 0.85 * (score / max_score), 3),
            category=_categorize(term),
        )
        for term, score in scores.items()
    ]
    keywords.sort(key=lambda k: (-k.importance, -len(k.keyword.split()), len(k.keyword), k.keyword.lower()))

    # Prefer complete phrases over their component single tokens (e.g. "REST APIs"
    # over "REST" and "APIs", "CI/CD" over "CI" and "CD").
    def _is_phrase(kw: JDKeyword) -> bool:
        return len(kw.keyword.split()) >= 2 or (len(kw.keyword) >= 3 and any(c in kw.keyword for c in "/+#"))

    selected: list[JDKeyword] = []
    for kw in [k for k in keywords if _is_phrase(k)] + [k for k in keywords if not _is_phrase(k)]:
        low = kw.keyword.lower()
        pattern = r"(?<![A-Za-z0-9+#])" + re.escape(low) + r"(?![A-Za-z0-9+#])"
        if any(re.search(pattern, other.keyword.lower()) for other in selected if other.keyword.lower() != low):
            continue
        if low in {other.keyword.lower() for other in selected}:
            continue
        selected.append(kw)
    selected.sort(key=lambda k: (-k.importance, k.keyword.lower()))
    return selected[:limit]


def _normalize_resume_input(resume: ResumeSections | Mapping[str, str] | str) -> tuple[str, dict[str, str], list[dict[str, str]]]:
    if isinstance(resume, ResumeSections):
        return resume.raw_text, resume.sections, resume.bullets
    if isinstance(resume, str):
        return resume, {}, []
    raw_text = "\n".join(resume.values())
    bullets: list[dict[str, str]] = []
    for section, content in resume.items():
        for line in content.splitlines():
            stripped = _BULLET_PREFIX_RE.sub("", line.strip())
            if stripped and (line.lstrip() != line or _BULLET_PREFIX_RE.match(line.strip())):
                bullets.append({"section": section, "text": stripped})
    return raw_text, dict(resume), bullets


def _collect_bullet_lines(raw_text: str, sections: Mapping[str, str], bullets: list[dict[str, str]]) -> list[str]:
    items = [b["text"].strip() for b in bullets if b.get("text", "").strip()]
    if items:
        return items
    for line in raw_text.splitlines():
        cleaned = _BULLET_PREFIX_RE.sub("", line.strip())
        if len(cleaned) >= 20:
            items.append(cleaned)
    if not items and sections:
        for content in sections.values():
            for line in content.splitlines():
                if len(line.strip()) >= 20:
                    items.append(line.strip())
    return items


def _is_metric(text: str) -> bool:
    for match in _METRIC_RE.finditer(text):
        token = match.group(0)
        if _YEAR_RE.fullmatch(token.strip()):
            continue
        return True
    return False


def compute_scores(
    resume: ResumeSections | Mapping[str, str] | str,
    jd_text: str,
) -> DeterministicAnalysis:
    """Compute transparent ATS subscores and keyword gaps."""
    raw_text, sections, bullets = _normalize_resume_input(resume)
    jd_keywords = extract_jd_keywords(jd_text)
    lower_resume = raw_text.lower()

    matched: list[str] = []
    gaps: list[KeywordGap] = []
    total_importance = sum(k.importance for k in jd_keywords) or 1.0
    matched_importance = 0.0
    for kw in jd_keywords:
        if term_in_text(kw.keyword, lower_resume):
            matched.append(kw.keyword)
            matched_importance += kw.importance
        else:
            gaps.append(
                KeywordGap(
                    keyword=kw.keyword,
                    importance=kw.importance,
                    category=kw.category,
                    in_resume=False,
                )
            )
    keyword_score = 100.0 * matched_importance / total_importance if jd_keywords else 55.0
    gaps.sort(key=lambda g: (-g.importance, g.keyword.lower()))

    lines = _collect_bullet_lines(raw_text, sections, bullets)
    if lines:
        action_hits = sum(1 for line in lines if line.split()[0].lower().strip(",:;") in ACTION_VERBS)
        metric_hits = sum(1 for line in lines if _is_metric(line))
        avg_len = sum(len(line) for line in lines) / len(lines)
        word_counts = [len(line.split()) for line in lines]
        avg_words = sum(word_counts) / len(word_counts)
        long_lines = sum(1 for line in lines if len(line) > 260)
    else:
        action_hits = metric_hits = 0
        avg_len = avg_words = 0.0
        long_lines = 0

    action_ratio = action_hits / len(lines) if lines else 0.0
    metric_ratio = metric_hits / len(lines) if lines else 0.0
    impact_score = 100.0 * (0.55 * min(1.0, action_ratio * 1.5) + 0.45 * min(1.0, metric_ratio * 2.0))
    if not lines:
        impact_score = 0.0

    present_sections = {name for name, content in sections.items() if content.strip()}
    if not present_sections:
        # Fallback: infer sections from raw text if no heading parse was supplied.
        for key, cues in {
            "summary": ("summary", "profile", "objective"),
            "experience": ("experience", "employment"),
            "skills": ("skills", "technologies"),
            "education": ("education", "university", "bachelor"),
            "projects": ("projects", "project"),
        }.items():
            if any(cue in lower_resume for cue in cues):
                present_sections.add(key)

    format_score = 15.0 * sum(1 for key in ("summary", "experience", "skills", "education") if key in present_sections)
    if "projects" in present_sections:
        format_score += 8.0
    if lines:
        format_score += 12.0
    char_count = len(re.sub(r"\s+", "", raw_text))
    if 350 <= char_count <= 8000:
        format_score += 10.0
    elif char_count >= 80:
        format_score += 5.0
    if _EMAIL_RE.search(raw_text) or _PHONE_RE.search(raw_text) or _LINKEDIN_RE.search(raw_text):
        format_score += 10.0
    format_score = min(100.0, format_score)

    length_fit = max(0.0, 1.0 - abs(avg_len - 115.0) / 160.0) if lines else 0.0
    words_fit = max(0.0, 1.0 - abs(avg_words - 16.0) / 22.0) if lines else 0.0
    wall_penalty = max(0.0, 1.0 - (long_lines / len(lines)) * 2.0) if lines else 0.5
    clarity_score = 100.0 * (0.4 * length_fit + 0.3 * words_fit + 0.3 * wall_penalty)

    subscores = {
        "keyword_match": round(keyword_score, 1),
        "impact": round(impact_score, 1),
        "format": round(format_score, 1),
        "clarity": round(clarity_score, 1),
    }
    ats_score = round(
        min(
            100.0,
            max(
                0.0,
                0.45 * keyword_score + 0.20 * impact_score + 0.20 * format_score + 0.15 * clarity_score,
            ),
        ),
        1,
    )
    return DeterministicAnalysis(
        ats_score=ats_score,
        subscores=subscores,
        matched_keywords=matched,
        keyword_gaps=gaps,
        jd_keywords=jd_keywords,
    )


def is_rewritable_bullet(section: str, text: str) -> bool:
    """Return True only for work/impact lines eligible for AI rewriting.

    Education degrees, language proficiency, contact details, headers and
    date/job-title lines must never be rewritten.
    """
    section_key = (section or "").strip().lower()
    if section_key not in _REWRITABLE_SECTIONS:
        return False
    line = sanitize_extracted_text(text, bullet_prefix="").strip()
    if len(line) < 25 or len(line.split()) < 5:
        return False
    if _CONTACT_LINE_RE.search(line) or _DATE_RANGE_RE.search(line) or _YEAR_ONLY_RE.match(line):
        return False
    if _NON_REWRITABLE_LINE_RE.search(line) or _HEADING_LIKE_RE.match(line):
        return False
    if line.isupper() and len(line) <= 60:
        return False
    if "|" in line and re.search(r"\b(?:19|20)\d{2}\b", line):
        return False
    if section_key == "skills":
        # Only actionable skills lines, not "Languages: Python, SQL" style lists.
        if _SKILL_CATEGORY_RE.match(line):
            return False
        first = line.split()[0].lower().strip(",:;")
        if first not in ACTION_VERBS and not _BULLET_PREFIX_RE.match(text):
            return False
    return True


def rewritable_lines(resume: ResumeSections) -> list[tuple[str, str]]:
    """Return ``(section, text)`` for every eligible rewrite target in the resume."""
    section_by_line: dict[str, str] = {}
    for name, content in resume.sections.items():
        for line in content.splitlines():
            text = _BULLET_PREFIX_RE.sub("", line.strip()).strip()
            if text:
                section_by_line[text] = name

    candidates: list[tuple[str, str]] = []
    seen: set[str] = set()
    for line in resume.raw_text.splitlines():
        text = _BULLET_PREFIX_RE.sub("", line.strip()).strip()
        if not text or text in seen:
            continue
        section = section_by_line.get(text, "other")
        if is_rewritable_bullet(section, text):
            seen.add(text)
            candidates.append((section, text))
    return candidates


def build_improved_resume(resume: ResumeSections, replacements: Mapping[str, str]) -> str:
    """Rebuild resume text by substituting accepted bullet rewrites in place."""
    clean_replacements = {
        original: sanitize_extracted_text(rewritten, bullet_prefix="").strip()
        for original, rewritten in replacements.items()
        if sanitize_extracted_text(rewritten, bullet_prefix="").strip()
    }
    eligible = {text for _, text in rewritable_lines(resume)}
    used: set[str] = set()
    out_lines: list[str] = []
    for line in resume.raw_text.splitlines():
        stripped = line.strip()
        if stripped in clean_replacements and stripped not in used:
            out_lines.append(line.replace(stripped, clean_replacements[stripped], 1))
            used.add(stripped)
        else:
            # Also handle bullet-prefixed lines whose text matches a suggestion original.
            content = _BULLET_PREFIX_RE.sub("", stripped)
            if content in clean_replacements and content not in used:
                prefix = stripped[: len(stripped) - len(content)]
                out_lines.append(prefix + clean_replacements[content])
                used.add(content)
            else:
                out_lines.append(line)
    # Append any eligible replacement whose original line was not found verbatim.
    for original, rewritten in clean_replacements.items():
        if original not in used and original in eligible:
            out_lines.append(f"- {rewritten}")
    return "\n".join(out_lines).strip()
