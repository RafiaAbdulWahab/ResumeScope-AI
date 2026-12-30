"""Shared pytest fixtures and PDF builders for backend tests."""

from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.main import app  # noqa: E402
from app.rate_limit import limiter  # noqa: E402

SAMPLE_DATA = BACKEND_ROOT / "sample_data"


def make_pdf_text(text: str, font_size: int = 9) -> bytes:
    """Build a real, text-extractable PDF from plain text using reportlab."""
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=LETTER)
    width, height = LETTER
    margin = 48
    max_chars = 96
    lines: list[str] = []
    for raw_line in (text or "").splitlines():
        line = raw_line.rstrip()
        if len(line) <= max_chars:
            lines.append(line)
        else:
            words = line.split()
            current = ""
            for word in words:
                if len(current) + len(word) + 1 > max_chars:
                    lines.append(current)
                    current = word
                else:
                    current = f"{current} {word}".strip()
            if current:
                lines.append(current)

    y = height - margin
    for line in lines:
        if y < margin:
            pdf.showPage()
            y = height - margin
        pdf.setFont("Helvetica", font_size)
        pdf.drawString(margin, y, line)
        y -= font_size + 4
    pdf.save()
    return buffer.getvalue()


def make_blank_pdf() -> bytes:
    """Build a valid PDF with no extractable text (simulates a scanned resume)."""
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=LETTER)
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


@pytest.fixture
def sample_resume_text() -> str:
    return (SAMPLE_DATA / "sample_resume.txt").read_text(encoding="utf-8")


@pytest.fixture
def sample_jd() -> str:
    return (SAMPLE_DATA / "sample_job_description.txt").read_text(encoding="utf-8")


@pytest.fixture
def sample_pdf_bytes(sample_resume_text: str) -> bytes:
    return make_pdf_text(sample_resume_text)


@pytest.fixture
def offline_env(monkeypatch):
    """Force deterministic offline analysis and prevent accidental network calls."""
    monkeypatch.setenv("AI_PROVIDER", "offline")
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("RATE_LIMIT_REQUESTS", "1000")
    monkeypatch.setenv("RATE_LIMIT_WINDOW_SECONDS", "60")
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture
def client(offline_env):
    with TestClient(app) as test_client:
        yield test_client
