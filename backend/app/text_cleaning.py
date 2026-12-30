"""Sanitize text extracted from PDFs with pdfplumber.

Fonts without a usable ``ToUnicode`` CMap cause pdfplumber to emit glyph
placeholders such as ``(cid:127)`` in place of bullet/dingbat characters. Those
artifacts leak into ATS scoring, RAG evidence, AI rewrites and exports unless
they are normalized immediately after extraction.
"""

from __future__ import annotations

import re

_CID_RE = re.compile(r"\(cid:\s*(\d+)\)", re.I)
_LEADING_CID_RE = re.compile(r"^(?:\s*\(cid:\s*\d+\)\s*)+", re.I)
_LEADING_BULLET_RE = re.compile(r"^[-•*◦▪●‣]\s*")
_SPACES_RE = re.compile(r"[ \t]+")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

# Private-use glyphs emitted by Wingdings/Symbol bullet fonts and unicode spaces.
_CHAR_REPLACEMENTS = {
    "\u00a0": " ",
    "\u2007": " ",
    "\u202f": " ",
    "\u2009": " ",
    "\uf0b7": "-",
    "\uf0a7": "-",
    "\uf0d8": "-",
    "\uf0fc": "-",
    "\uf0a2": "-",
}


def sanitize_extracted_text(text: str, *, bullet_prefix: str = "- ") -> str:
    """Normalize CID glyph artifacts and whitespace while preserving line breaks.

    Leading ``(cid:...)`` markers (commonly ``(cid:127)`` for bullets) become
    clean bullet prefixes; any remaining ``(cid:\\d+)`` placeholders are stripped.
    Horizontal whitespace and excessive blank lines are collapsed without joining
    real lines or dropping experience bullets.
    """
    if not text:
        return ""

    normalized = text
    for src, dst in _CHAR_REPLACEMENTS.items():
        normalized = normalized.replace(src, dst)
    normalized = _CONTROL_RE.sub(" ", normalized)

    lines: list[str] = []
    for raw_line in normalized.splitlines():
        line = raw_line.strip()
        leading = _LEADING_CID_RE.match(line)
        prefix = ""
        if leading:
            prefix = bullet_prefix
            line = _LEADING_BULLET_RE.sub("", line[leading.end():])

        line = _SPACES_RE.sub(" ", _CID_RE.sub(" ", line)).strip()
        if not line:
            if not prefix and lines and lines[-1] != "":
                lines.append("")
            continue
        lines.append(f"{prefix}{line}")
    return "\n".join(lines).strip()
