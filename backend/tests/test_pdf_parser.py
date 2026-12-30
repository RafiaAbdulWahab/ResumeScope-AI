"""Tests for PDF validation, extraction and section splitting."""

from __future__ import annotations

import pytest

from app.pdf_parser import ResumeParseError, parse_resume_pdf
from tests.conftest import make_blank_pdf


def test_valid_pdf_extracts_sections_and_bullets(sample_pdf_bytes: bytes):
    result = parse_resume_pdf("maya_chen.pdf", "application/pdf", sample_pdf_bytes)
    assert "Maya Chen" in result.raw_text
    assert "Northwind Analytics" in result.raw_text
    assert "experience" in result.sections
    assert "skills" in result.sections
    assert "education" in result.sections
    assert "Python" in result.sections["skills"]
    assert len(result.bullets) >= 8
    assert any("Airflow" in bullet["text"] for bullet in result.bullets)


def test_octet_stream_content_type_accepted(sample_pdf_bytes: bytes):
    result = parse_resume_pdf("resume.pdf", "application/octet-stream", sample_pdf_bytes)
    assert len(result.raw_text) > 80


def test_wrong_extension_rejected(sample_pdf_bytes: bytes):
    with pytest.raises(ResumeParseError) as exc:
        parse_resume_pdf("resume.docx", "application/pdf", sample_pdf_bytes)
    assert exc.value.status_code == 400
    assert ".pdf" in exc.value.message


def test_wrong_magic_bytes_rejected():
    with pytest.raises(ResumeParseError) as exc:
        parse_resume_pdf("resume.pdf", "application/pdf", b"NOT A PDF FILE" + b"x" * 200)
    assert exc.value.status_code == 400
    assert "%PDF-" in exc.value.message


def test_invalid_content_type_rejected(sample_pdf_bytes: bytes):
    with pytest.raises(ResumeParseError) as exc:
        parse_resume_pdf("resume.pdf", "image/png", sample_pdf_bytes)
    assert exc.value.status_code == 400


def test_oversize_pdf_rejected(sample_pdf_bytes: bytes, monkeypatch):
    monkeypatch.setenv("MAX_FILE_SIZE_MB", "0")
    with pytest.raises(ResumeParseError) as exc:
        parse_resume_pdf("resume.pdf", "application/pdf", sample_pdf_bytes)
    assert exc.value.status_code == 413
    assert "too large" in exc.value.message.lower()


def test_scanned_or_empty_pdf_rejected():
    with pytest.raises(ResumeParseError) as exc:
        parse_resume_pdf("scanned.pdf", "application/pdf", make_blank_pdf())
    assert exc.value.status_code == 400
    assert "scanned or empty" in exc.value.message.lower()


def test_corrupt_pdf_with_magic_header_rejected():
    with pytest.raises(ResumeParseError) as exc:
        parse_resume_pdf("broken.pdf", "application/pdf", b"%PDF-1.4\n" + b"garbage" * 50)
    assert exc.value.status_code == 400


def test_cid127_bullet_artifact_is_cleaned(offline_env, sample_jd):
    """(cid:127) PDF bullet artifacts become clean bullets across the pipeline."""
    from app.ai_client import generate_analysis
    from app.exporter import export_resume
    from app.rag import chunk_resume
    from app.scoring import compute_scores
    from app.text_cleaning import sanitize_extracted_text
    from tests.conftest import make_pdf_text

    assert sanitize_extracted_text("(cid:127) Design websites and interfaces") == (
        "- Design websites and interfaces"
    )

    pdf_text = (
        "Maya Chen\n"
        "Senior Data Engineer | Seattle, WA\n"
        "maya.chen@example.com | linkedin.com/in/mayachen\n"
        "EXPERIENCE\n"
        "(cid:127) Design websites and interfaces for 40 analysts using Python.\n"
        "(cid:127)  Led SQL ETL pipelines with 99.4% uptime and FastAPI.\n"
        "TECHNICAL SKILLS\n"
        "Python, SQL, FastAPI (cid:149) Docker, AWS\n"
    )
    resume = parse_resume_pdf("cid_bullets.pdf", "application/pdf", make_pdf_text(pdf_text))

    assert "(cid:" not in resume.raw_text
    assert "- Design websites and interfaces for 40 analysts using Python." in resume.raw_text
    assert "- Led SQL ETL pipelines with 99.4% uptime and FastAPI." in resume.raw_text
    assert "FastAPI Docker" in resume.raw_text
    assert any(
        bullet["text"] == "Design websites and interfaces for 40 analysts using Python."
        for bullet in resume.bullets
    )
    assert all("(cid:" not in text for text in resume.sections.values())

    # Cleaned text feeds scoring, RAG chunks/evidence, rewrites and exports.
    assert 0 <= compute_scores(resume, sample_jd).ats_score <= 100
    assert all("(cid:" not in chunk.text for chunk in chunk_resume(resume))
    analysis = generate_analysis(resume, sample_jd)
    assert "(cid:" not in analysis.improved_resume
    assert all("(cid:" not in s.original and "(cid:" not in s.rewritten for s in analysis.suggestions)
    assert all("(cid:" not in e for s in analysis.suggestions for e in s.grounded_in)
    pdf_bytes, _, _ = export_resume(analysis.improved_resume, "pdf", "clean")
    docx_bytes, _, _ = export_resume(analysis.improved_resume, "docx", "clean")
    assert pdf_bytes.startswith(b"%PDF-")
    assert docx_bytes.startswith(b"PK")
