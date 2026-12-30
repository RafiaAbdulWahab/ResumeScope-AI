"""Export improved resume content as professionally formatted PDF or DOCX bytes."""

from __future__ import annotations

import io
import os
import re
import unicodedata
from xml.sax.saxutils import escape

from docx import Document
from docx.shared import Inches, Pt
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from app.text_cleaning import sanitize_extracted_text

_SECTION_NAMES = {
    "summary", "professional summary", "profile", "objective", "experience",
    "work experience", "professional experience", "employment", "skills",
    "technical skills", "education", "projects", "certifications", "awards",
}
_BULLET_RE = re.compile(r"^\s*(?:[-•*◦▪●‣]|\d{1,2}[.)]|[a-zA-Z][.)])\s+")


def _safe_filename(filename: str, ext: str) -> str:
    base = os.path.basename((filename or "").strip())
    base = os.path.splitext(base)[0]
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip(" ._-")
    if not base:
        base = "improved_resume"
    return f"{base}.{ext}"


def _clean_text(line: str) -> str:
    text = unicodedata.normalize("NFKD", sanitize_extracted_text(line))
    replacements = {
        "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
        "\u2013": "-", "\u2014": "-", "\u2022": "-", "\u00a0": " ",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", "replace").decode("latin-1")


def _classify_lines(content: str) -> list[tuple[str, str]]:
    lines = [_clean_text(line.strip()) for line in (content or "").splitlines()]
    classified: list[tuple[str, str]] = []
    first_nonempty = True
    for line in lines:
        if not line:
            continue
        normalized = re.sub(r"[:–—-]+$", "", line).strip().lower()
        is_bullet = bool(_BULLET_RE.match(line)) or line.startswith("•")
        body = _BULLET_RE.sub("", line).strip() if is_bullet else line
        if first_nonempty:
            classified.append(("title", body))
            first_nonempty = False
        elif normalized in _SECTION_NAMES or (len(line) <= 55 and line.isupper() and not is_bullet):
            classified.append(("heading", re.sub(r"[:–—-]+$", "", line).strip()))
        elif is_bullet:
            classified.append(("bullet", body))
        else:
            classified.append(("body", body))
    return classified


def _export_pdf(content: str, filename: str) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.8 * inch,
        rightMargin=0.8 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
        title=os.path.splitext(filename)[0],
        author="ResumeScope AI",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ResumeTitle", parent=styles["Title"], fontName="Helvetica-Bold",
        fontSize=18, leading=22, spaceAfter=10, alignment=0,
    )
    heading_style = ParagraphStyle(
        "ResumeHeading", parent=styles["Heading2"], fontName="Helvetica-Bold",
        fontSize=11.5, leading=15, spaceBefore=12, spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "ResumeBody", parent=styles["BodyText"], fontName="Helvetica",
        fontSize=9.5, leading=13, spaceAfter=4,
    )
    bullet_style = ParagraphStyle(
        "ResumeBullet", parent=body_style, leftIndent=14, bulletIndent=4, spaceAfter=3,
    )

    story = []
    for kind, text in _classify_lines(content):
        safe = escape(text)
        if kind == "title":
            story.append(Paragraph(safe, title_style))
            story.append(Spacer(1, 4))
        elif kind == "heading":
            story.append(Paragraph(safe, heading_style))
        elif kind == "bullet":
            story.append(Paragraph(safe, bullet_style, bulletText="•"))
        else:
            story.append(Paragraph(safe, body_style))
    if not story:
        story.append(Paragraph("", body_style))
    doc.build(story)
    return buffer.getvalue()


def _export_docx(content: str, filename: str) -> bytes:
    buffer = io.BytesIO()
    doc = Document()
    doc.core_properties.title = os.path.splitext(filename)[0]
    doc.core_properties.author = "ResumeScope AI"
    for section in doc.sections:
        section.top_margin = Inches(0.7)
        section.bottom_margin = Inches(0.7)
        section.left_margin = Inches(0.8)
        section.right_margin = Inches(0.8)

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10)

    for kind, text in _classify_lines(content):
        if kind == "title":
            paragraph = doc.add_paragraph()
            run = paragraph.add_run(text)
            run.bold = True
            run.font.size = Pt(17)
            paragraph.paragraph_format.space_after = Pt(6)
        elif kind == "heading":
            heading = doc.add_heading(text, level=2)
            heading.paragraph_format.space_before = Pt(12)
            heading.paragraph_format.space_after = Pt(4)
        elif kind == "bullet":
            paragraph = doc.add_paragraph(text, style="List Bullet")
            paragraph.paragraph_format.space_after = Pt(4)
            paragraph.paragraph_format.line_spacing = 1.1
        else:
            paragraph = doc.add_paragraph(text)
            paragraph.paragraph_format.space_after = Pt(4)
            paragraph.paragraph_format.line_spacing = 1.1
    doc.save(buffer)
    return buffer.getvalue()


def export_resume(content: str, fmt: str, filename: str) -> tuple[bytes, str, str]:
    """Return ``(file_bytes, media_type, safe_filename)`` for the requested format."""
    fmt = (fmt or "").lower()
    if fmt == "pdf":
        return _export_pdf(content, filename), "application/pdf", _safe_filename(filename, "pdf")
    if fmt == "docx":
        return (
            _export_docx(content, filename),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            _safe_filename(filename, "docx"),
        )
    raise ValueError("Unsupported export format: expected 'pdf' or 'docx'")
