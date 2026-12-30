"""Retrieval-augmented evidence selection and anti-hallucination grounding.

Chunks the resume and JD, embeds them with the offline embedder, retrieves the
most relevant evidence for each suggestion, and verifies that rewrites do not
invent companies/organizations, years/date ranges, metrics, or technical skills.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable, Mapping

from app.embeddings import cosine_similarity, embed_cached
from app.lexicon import ACTION_VERBS, MONTHS, ORG_STOPWORDS, TECH_SKILLS
from app.schemas import ResumeSections, Suggestion
from app.scoring import term_in_text

_WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9+#./&-]*")
_CAP_SEQUENCE_RE = re.compile(
    r"\b[A-Z][A-Za-z0-9&.'-]*(?:\s+(?:(?:of|the|and|for|de|la)\s+)?[A-Z][A-Za-z0-9&.'-]*){0,3}\b"
)
_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
_DATE_RANGE_RE = re.compile(
    r"(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+)?"
    r"(?:19|20)\d{2}\s*(?:-|–|—|to)\s*"
    r"(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+)?"
    r"(?:present|current|(?:19|20)\d{2})",
    re.I,
)
_METRIC_RE = re.compile(r"\b\d+(?:\.\d+)?\s*%|\$\s?\d[\d,.]*[kKmM]?|\b\d+(?:\.\d+)?\+?\b")
_CAMEL_RE = re.compile(r"\b[a-z]*[A-Z][A-Za-z0-9+#.-]*\b")


@dataclass(frozen=True)
class Chunk:
    name: str
    text: str
    source: str = "resume"  # "resume" | "job_description"
    score: float = 0.0

    def evidence_label(self, max_chars: int = 240) -> str:
        snippet = re.sub(r"\s+", " ", self.text).strip()
        if len(snippet) > max_chars:
            snippet = snippet[:max_chars].rsplit(" ", 1)[0] + "..."
        return f"{self.source}:{self.name}: {snippet}"


@dataclass
class ResumeFacts:
    years: set[str] = field(default_factory=set)
    date_ranges: set[str] = field(default_factory=set)
    orgs: set[str] = field(default_factory=set)
    metrics: set[str] = field(default_factory=set)
    raw_text_lower: str = ""

    @classmethod
    def from_text(cls, text: str) -> "ResumeFacts":
        return cls(
            years=_extract_years(text),
            date_ranges=_extract_date_ranges(text),
            orgs=_extract_proper_nouns(text),
            metrics=_extract_metrics(text),
            raw_text_lower=(text or "").lower(),
        )


@dataclass
class GroundingResult:
    ok: bool
    added_terms: list[str] = field(default_factory=list)
    grounded_in: list[str] = field(default_factory=list)
    violations: list[str] = field(default_factory=list)


def _compact(value: str) -> str:
    return re.sub(r"\s+", "", value.lower())


def _extract_years(text: str) -> set[str]:
    return set(_YEAR_RE.findall(text or ""))


def _extract_date_ranges(text: str) -> set[str]:
    return {_compact(m.group(0)) for m in _DATE_RANGE_RE.finditer(text or "")}


def _extract_metrics(text: str) -> set[str]:
    found: set[str] = set()
    for match in _METRIC_RE.finditer(text or ""):
        token = match.group(0).strip()
        if _YEAR_RE.fullmatch(token):
            continue
        found.add(_compact(token))
    return found


def _extract_proper_nouns(text: str) -> set[str]:
    """Heuristically extract organization-like capitalized proper nouns."""
    orgs: set[str] = set()
    for match in _CAP_SEQUENCE_RE.finditer(text or ""):
        phrase = match.group(0).strip()
        parts = [p.lower().strip(".,'&-") for p in phrase.split() if p.lower().strip(".,'&-")]
        if not parts:
            continue
        if any(part in ORG_STOPWORDS for part in parts):
            continue
        if any(term_in_text(part, " ".join(TECH_SKILLS)) for part in parts):
            continue
        if all(len(part) <= 3 and part.isupper() for part in parts):
            continue
        if len(parts) == 1 and len(parts[0]) < 3:
            continue
        orgs.add(" ".join(parts))
    return orgs


def extract_technical_terms(text: str, jd_keywords: Iterable[str] = ()) -> set[str]:
    """Extract technical skill tokens present in ``text``."""
    jd_lower = {k.lower() for k in jd_keywords}
    terms: set[str] = set()
    for token in _WORD_RE.findall(text or ""):
        cleaned = token.lower().strip(".,;:()[]")
        if cleaned in TECH_SKILLS or cleaned in jd_lower or any(c in cleaned for c in "+#"):
            terms.add(cleaned)
    for match in _CAMEL_RE.finditer(text or ""):
        raw = match.group(0)
        token = raw.lower()
        # True CamelCase/acronym tokens only; avoid capitalized action verbs.
        if len(token) >= 3 and token not in MONTHS and token not in ACTION_VERBS and any(c.isupper() for c in raw[1:]):
            terms.add(token)
    return terms


def chunk_resume(
    sections: ResumeSections | Mapping[str, str],
    max_chars: int = 650,
    overlap: int = 100,
) -> list[Chunk]:
    """Split parsed resume sections into overlapping, labeled evidence chunks."""
    section_map = sections.sections if isinstance(sections, ResumeSections) else dict(sections)
    chunks: list[Chunk] = []
    for name, content in section_map.items():
        text = re.sub(r"[ \t]+", " ", (content or "").strip())
        if not text:
            continue
        if len(text) <= max_chars:
            chunks.append(Chunk(name=name, text=text, source="resume"))
            continue
        start = 0
        while start < len(text):
            end = min(len(text), start + max_chars)
            if end < len(text):
                space = text.rfind(" ", start + max_chars // 2, end)
                if space > start:
                    end = space
            piece = text[start:end].strip()
            if piece:
                chunks.append(Chunk(name=name, text=piece, source="resume"))
            if end >= len(text):
                break
            start = max(end - overlap, start + 1)
    return chunks


def chunk_jd(jd_text: str, max_chars: int = 600) -> list[Chunk]:
    """Split a job description into requirement/phrase chunks for retrieval."""
    text = (jd_text or "").strip()
    if not text:
        return []
    lines = [re.sub(r"\s+", " ", line).strip(" -•*\t") for line in text.splitlines()]
    lines = [line for line in lines if len(line) >= 12]
    if not lines:
        lines = [text]
    chunks: list[Chunk] = []
    buffer: list[str] = []
    size = 0
    for line in lines:
        if buffer and size + len(line) > max_chars:
            chunks.append(Chunk(name="job_description", text=" ".join(buffer), source="job_description"))
            buffer, size = [], 0
        buffer.append(line)
        size += len(line) + 1
    if buffer:
        chunks.append(Chunk(name="job_description", text=" ".join(buffer), source="job_description"))
    return chunks


def retrieve_evidence(
    query: str,
    chunks: Iterable[Chunk],
    top_k: int = 4,
) -> list[Chunk]:
    """Return the ``top_k`` chunks most similar to ``query`` by cosine similarity."""
    chunk_list = list(chunks)
    if not chunk_list or not (query or "").strip():
        return []
    query_vec = embed_cached(query.strip())
    scored: list[Chunk] = []
    for chunk in chunk_list:
        vec = embed_cached(f"{chunk.name}: {chunk.text}")
        scored.append(
            Chunk(
                name=chunk.name,
                text=chunk.text,
                source=chunk.source,
                score=cosine_similarity(list(query_vec), list(vec)),
            )
        )
    scored.sort(key=lambda c: -c.score)
    return scored[:top_k]


def verify_grounding(
    original: str,
    rewritten: str,
    facts: ResumeFacts,
    jd_keywords: Iterable[str] = (),
    evidence: Iterable[Chunk] = (),
) -> GroundingResult:
    """Verify that a rewritten bullet introduces no fabricated facts or skills.

    Rules:
      * No new 4-digit years or date ranges.
      * No new organization-like proper nouns.
      * No new numeric metrics/percentages.
      * Any newly introduced technical skill must appear in the resume or JD
        *and* in retrieved evidence.
    """
    violations: list[str] = []
    new_years = _extract_years(rewritten) - facts.years
    if new_years:
        violations.append(f"invented year(s): {', '.join(sorted(new_years))}")

    new_ranges = _extract_date_ranges(rewritten) - facts.date_ranges
    if new_ranges:
        violations.append(f"invented date range(s): {', '.join(sorted(new_ranges))}")

    new_orgs = _extract_proper_nouns(rewritten) - facts.orgs
    if new_orgs:
        violations.append(f"invented organization(s): {', '.join(sorted(new_orgs))}")

    new_metrics = _extract_metrics(rewritten) - _extract_metrics(original) - facts.metrics
    if new_metrics:
        violations.append(f"invented metric(s): {', '.join(sorted(new_metrics))}")

    jd_terms = {k.lower() for k in jd_keywords}
    original_terms = extract_technical_terms(original, jd_keywords)
    rewritten_terms = extract_technical_terms(rewritten, jd_keywords)
    new_terms = rewritten_terms - original_terms
    evidence_text = " ".join(chunk.text.lower() for chunk in evidence).strip()
    added_terms: list[str] = []
    for term in sorted(new_terms):
        in_source = term in facts.raw_text_lower or term in jd_terms or term in TECH_SKILLS
        in_evidence = term in evidence_text
        if not (in_source and in_evidence):
            violations.append(f"ungrounded technical term: {term}")
        else:
            added_terms.append(term)

    grounded_in = [chunk.evidence_label() for chunk in list(evidence)[:3]]
    return GroundingResult(
        ok=not violations,
        added_terms=added_terms,
        grounded_in=grounded_in,
        violations=violations,
    )


def annotate_suggestions(
    suggestions: Iterable[Suggestion],
    resume: ResumeSections,
    jd_text: str,
    jd_keywords: Iterable[str] = (),
    max_suggestions: int = 8,
) -> list[Suggestion]:
    """Retrieve evidence for each suggestion and drop/summarize ungrounded ones."""
    facts = ResumeFacts.from_text(resume.raw_text)
    corpus = chunk_resume(resume) + chunk_jd(jd_text)
    keyword_list = list(jd_keywords)
    accepted: list[Suggestion] = []

    for suggestion in suggestions:
        if len(accepted) >= max_suggestions:
            break
        query = " ".join([suggestion.original, suggestion.rewritten, *keyword_list[:8]])
        evidence = retrieve_evidence(query, corpus, top_k=5)
        check = verify_grounding(
            original=suggestion.original,
            rewritten=suggestion.rewritten,
            facts=facts,
            jd_keywords=keyword_list,
            evidence=evidence,
        )
        if not check.ok:
            continue
        evidence_labels = list(check.grounded_in)
        # Ensure every added term has explicit supporting evidence in the annotation.
        for term in check.added_terms:
            if term not in " ".join(evidence_labels).lower():
                for chunk in corpus:
                    if term_in_text(term, chunk.text):
                        evidence_labels.append(chunk.evidence_label())
                        break
        suggestion.grounded_in = evidence_labels[:4]
        suggestion.added_terms = check.added_terms
        accepted.append(suggestion)
    return accepted
