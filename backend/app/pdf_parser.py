"""PDF validation, text extraction and lightweight resume section detection."""

from __future__ import annotations

import io
import re
from typing import Iterable

import pdfplumber

from app.config import settings
from app.schemas import ResumeSections
from app.text_cleaning import sanitize_extracted_text

SECTION_ORDER = ("summary", "experience", "skills", "education", "projects", "other")

_HEADING_MAP: dict[str, str] = {
    "summary": "summary",
    "professional summary": "summary",
    "profile": "summary",
    "professional profile": "summary",
    "objective": "summary",
    "career objective": "summary",
    "executive summary": "summary",
    "about": "summary",
    "about me": "summary",
    "experience": "experience",
    "work experience": "experience",
    "professional experience": "experience",
    "employment": "experience",
    "employment history": "experience",
    "work history": "experience",
    "career history": "experience",
    "internships": "experience",
    "skills": "skills",
    "technical skills": "skills",
    "core skills": "skills",
    "core competencies": "skills",
    "competencies": "skills",
    "technologies": "skills",
    "tech stack": "skills",
    "tools": "skills",
    "skills & tools": "skills",
    "skills and tools": "skills",
    "education": "education",
    "academic background": "education",
    "education & certifications": "education",
    "qualifications": "education",
    "certifications": "education",
    "projects": "projects",
    "personal projects": "projects",
    "selected projects": "projects",
    "key projects": "projects",
    "project experience": "projects",
    "portfolio": "projects",
    "publications": "projects",
    "awards": "projects",
    "additional information": "other",
    "languages": "other",
    "interests": "other",
}

_BULLET_RE = re.compile(r"^\s*(?:[-•*◦▪●‣]|(?:\d{1,2}[.)])\s+|[a-zA-Z]\s+)\s*(.+)$")
_NUMBERED_HEADING_RE = re.compile(r"^\s*(?:\d{1,2}[.)]|section\s+\d+[:.)]?)\s*(.+?)\s*:?\s*$", re.I)
_ALLOWED_CONTENT_TYPES = {"application/pdf", "application/octet-stream"}


class ResumeParseError(Exception):
    """Structured error raised when a resume PDF fails validation or extraction."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _clean_line(line: str) -> str:
    return sanitize_extracted_text(line)


def _classify_heading(line: str) -> str | None:
    cleaned = _clean_line(line)
    if not cleaned or len(cleaned) > 80 or cleaned.endswith("."):
        return None
    if cleaned.startswith(("-", "•", "*")):
        return None

    candidate = _NUMBERED_HEADING_RE.match(cleaned)
    if candidate:
        cleaned = candidate.group(1).strip()

    normalized = re.sub(r"[:–—\-]+$", "", cleaned).strip().lower()
    normalized = re.sub(r"\s+", " ", normalized)
    if normalized in _HEADING_MAP:
        return _HEADING_MAP[normalized]

    letters = [c for c in cleaned if c.isalpha()]
    if (
        len(letters) >= 3
        and cleaned.isupper()
        and not any(ch.isdigit() for ch in cleaned)
        and len(cleaned.split()) <= 6
    ):
        # All-caps short lines in a resume are almost always headings.
        for key, value in _HEADING_MAP.items():
            if key in normalized:
                return value
        return "other"
    return None


def _is_continuation(previous: str, line: str) -> bool:
    """Detect a soft-wrapped PDF line that belongs to the previous bullet/line."""
    if not previous or not line:
        return False
    if _classify_heading(line) is not None or _BULLET_RE.match(line):
        return False
    if "@" in line or "|" in line or "linkedin.com" in line.lower():
        return False
    if previous.endswith((".", "!", "?", ":", "|")):
        return False
    first_word = line.split()[0]
    if first_word[:1].islower():
        return True
    # A wrapped bullet can continue with a capitalized proper noun or number.
    return bool(_BULLET_RE.match(previous)) and len(previous) >= 40


def _join_wrapped_lines(lines: Iterable[str]) -> list[str]:
    """Rejoin soft-wrapped PDF lines so bullets remain whole sentences."""
    joined: list[str] = []
    for raw_line in lines:
        line = _clean_line(raw_line)
        if not line:
            continue
        if joined and _is_continuation(joined[-1], line):
            joined[-1] = f"{joined[-1]} {line}"
        else:
            joined.append(line)
    return joined


def _split_into_sections(lines: Iterable[str]) -> tuple[dict[str, str], list[dict[str, str]]]:
    buckets: dict[str, list[str]] = {name: [] for name in SECTION_ORDER}
    bullets: list[dict[str, str]] = []
    current = "other"

    for line in lines:
        heading = _classify_heading(line)
        if heading is not None:
            current = heading
            continue

        buckets[current].append(line)
        bullet_match = _BULLET_RE.match(line)
        if bullet_match:
            text = _clean_line(bullet_match.group(1))
            if len(text) >= 8:
                bullets.append({"section": current, "text": text})

    sections = {name: "\n".join(items) for name, items in buckets.items() if items}
    return sections, bullets


def parse_resume_pdf(
    filename: str,
    content_type: str | None,
    data: bytes,
) -> ResumeSections:
    """Validate and extract text/sections from an uploaded PDF resume.

    Raises ``ResumeParseError`` with a user-facing message for every invalid case.
    """
    if not filename or not filename.lower().endswith(".pdf"):
        raise ResumeParseError("Invalid file: only .pdf resumes are accepted.", 400)

    if content_type:
        mime = content_type.split(";", 1)[0].strip().lower()
        if mime and mime not in _ALLOWED_CONTENT_TYPES:
            raise ResumeParseError(
                "Invalid content type: expected application/pdf or application/octet-stream.",
                400,
            )

    max_bytes = settings.max_file_size_bytes
    if len(data) > max_bytes:
        limit_mb = max_bytes / (1024 * 1024)
        raise ResumeParseError(f"File is too large. Maximum allowed size is {limit_mb:g} MB.", 413)

    if not data.startswith(b"%PDF-"):
        raise ResumeParseError("Invalid PDF file: header must start with '%PDF-'.", 400)

    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            extracted = "\n".join(page.extract_text() or "" for page in pdf.pages)
    except Exception as exc:  # pragma: no cover - defensive for malformed PDFs
        raise ResumeParseError(f"Could not read PDF file: {exc}", 400) from exc

    cleaned_text = sanitize_extracted_text(extracted)
    non_ws_chars = len(re.sub(r"\s+", "", cleaned_text))
    if non_ws_chars < settings.min_text_chars:
        raise ResumeParseError(
            "Resume PDF appears to be scanned or empty: not enough extractable text "
            f"(found {non_ws_chars} characters, need at least {settings.min_text_chars}).",
            400,
        )

    joined_lines = _join_wrapped_lines(cleaned_text.splitlines())
    raw_text = "\n".join(joined_lines).strip()
    sections, bullets = _split_into_sections(joined_lines)
    return ResumeSections(
        raw_text=raw_text,
        sections=sections,
        bullets=bullets,
        filename=filename,
    )
