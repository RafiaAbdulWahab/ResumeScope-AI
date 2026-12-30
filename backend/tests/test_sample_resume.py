"""End-to-end API tests with the realistic sample resume and job description."""

from __future__ import annotations

import json

from app.rag import (
    ResumeFacts,
    _extract_date_ranges,
    _extract_proper_nouns,
    _extract_years,
)
from app.scoring import term_in_text

ANALYSIS_KEYS = {
    "analysis_id", "ats_score", "subscores", "keyword_gaps", "matched_keywords",
    "suggestions", "improved_resume", "engine", "resume_name",
}
SUBSCORE_KEYS = {"keyword_match", "impact", "format", "clarity"}
SUGGESTION_KEYS = {"id", "section", "original", "rewritten", "rationale", "grounded_in", "added_terms"}


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in text.strip().split("\n\n"):
        name = None
        data = None
        for line in block.splitlines():
            if line.startswith("event: "):
                name = line[len("event: ") :].strip()
            elif line.startswith("data: "):
                data = json.loads(line[len("data: ") :])
        if name and data is not None:
            events.append((name, data))
    return events


def _post_files(client, pdf_bytes: bytes, jd: str, path: str = "/api/analyze", filename: str = "sample_resume.pdf"):
    return client.post(
        path,
        files={"file": (filename, pdf_bytes, "application/pdf")},
        data={"job_description": jd},
    )


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert "engine" in response.json()
    alias = client.get("/health")
    assert alias.status_code == 200
    assert alias.json() == response.json()


def test_analyze_returns_grounded_result(client, sample_pdf_bytes, sample_jd, sample_resume_text):
    response = _post_files(client, sample_pdf_bytes, sample_jd)
    assert response.status_code == 200, response.text
    result = response.json()
    assert set(result.keys()) == ANALYSIS_KEYS
    assert result["engine"] == "offline-fallback"
    assert result["resume_name"] == "sample_resume.pdf"
    assert 0 <= result["ats_score"] <= 100
    assert set(result["subscores"].keys()) == SUBSCORE_KEYS
    assert all(0 <= v <= 100 for v in result["subscores"].values())
    assert result["keyword_gaps"]
    assert all(set(g.keys()) == {"keyword", "importance", "category", "in_resume"} for g in result["keyword_gaps"])
    assert result["matched_keywords"]
    assert result["suggestions"]
    assert isinstance(result["improved_resume"], str) and len(result["improved_resume"]) > 200

    facts = ResumeFacts.from_text(sample_resume_text)
    combined = (sample_resume_text + "\n" + sample_jd).lower()
    for suggestion in result["suggestions"]:
        assert set(suggestion.keys()) == SUGGESTION_KEYS
        assert suggestion["grounded_in"], "Suggestion must carry evidence"
        original, rewritten = suggestion["original"], suggestion["rewritten"]
        assert original in sample_resume_text, "Suggestion original must be a real resume line"
        assert rewritten != original

        # No invented years, date ranges, companies/organizations, or metrics.
        assert _extract_years(rewritten) <= facts.years
        assert _extract_date_ranges(rewritten) <= facts.date_ranges
        invented_orgs = _extract_proper_nouns(rewritten) - facts.orgs
        assert not invented_orgs, f"Invented organizations: {invented_orgs}"
        for year in _extract_years(rewritten):
            assert year in sample_resume_text

        # Any added technical term must be in resume/JD and in retrieved evidence.
        evidence_text = " ".join(suggestion["grounded_in"]).lower()
        for term in suggestion["added_terms"]:
            assert term_in_text(term, combined), f"Ungrounded term: {term}"
            assert term.lower() in evidence_text, f"Term missing from evidence: {term}"

    # Improved resume preserves grounded facts.
    assert _extract_years(result["improved_resume"]) <= facts.years
    assert not (_extract_proper_nouns(result["improved_resume"]) - facts.orgs)


def test_stream_emits_contract_events(client, sample_pdf_bytes, sample_jd, sample_resume_text):
    response = _post_files(client, sample_pdf_bytes, sample_jd, path="/api/analyze/stream")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(response.text)
    names = [name for name, _ in events]
    assert names[0] == "status"
    assert "result" in names
    assert names[-1] == "done"
    assert "error" not in names

    status_events = [data for name, data in events if name == "status"]
    assert all("stage" in s and "message" in s for s in status_events)

    result = next(data for name, data in events if name == "result")
    assert set(result.keys()) == ANALYSIS_KEYS
    assert result["engine"] == "offline-fallback"

    suggestion_events = [data for name, data in events if name == "suggestion"]
    assert suggestion_events
    by_id: dict[str, str] = {}
    for event in suggestion_events:
        assert {"index", "id", "token", "section", "original", "rewritten", "first"} == set(event.keys())
        sid = event["id"]
        if event["first"]:
            by_id[sid] = ""
        by_id[sid] += event["token"]

    assert set(by_id.keys()) == {s["id"] for s in result["suggestions"]}
    for suggestion in result["suggestions"]:
        assert by_id[suggestion["id"]] == suggestion["rewritten"]

    done = events[-1][1]
    assert done == {
        "analysis_id": result["analysis_id"],
        "total_suggestions": len(result["suggestions"]),
    }


def test_export_pdf_and_docx(client, sample_pdf_bytes, sample_jd):
    analysis = _post_files(client, sample_pdf_bytes, sample_jd).json()
    content = analysis["improved_resume"]

    pdf_response = client.post(
        "/api/export",
        json={"content": content, "format": "pdf", "filename": "Maya Chen Resume"},
    )
    assert pdf_response.status_code == 200
    assert pdf_response.content.startswith(b"%PDF-")
    assert "attachment" in pdf_response.headers["content-disposition"]
    assert "Maya_Chen_Resume.pdf" in pdf_response.headers["content-disposition"]

    docx_response = client.post(
        "/api/export",
        json={"content": content, "format": "docx", "filename": "improved_resume"},
    )
    assert docx_response.status_code == 200
    assert docx_response.content.startswith(b"PK")
    assert "improved_resume.docx" in docx_response.headers["content-disposition"]

    # Improved bullets are substituted in place (not appended), with clean export spacing.
    import io

    import pdfplumber
    from docx import Document

    from app.exporter import _classify_lines

    assert ", leveraging AI." not in content
    suggestions = analysis["suggestions"]
    assert suggestions
    for suggestion in suggestions:
        assert suggestion["original"] not in content
        assert suggestion["rewritten"] in content
    bullet_texts = [text for kind, text in _classify_lines(content) if kind == "bullet"]
    assert suggestions[0]["rewritten"] in bullet_texts

    with pdfplumber.open(io.BytesIO(pdf_response.content)) as pdf:
        pdf_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    assert suggestions[0]["rewritten"][:60] in pdf_text
    assert "B.S. in Computer Science" in pdf_text

    doc = Document(io.BytesIO(docx_response.content))
    docx_paragraphs = [p.text for p in doc.paragraphs]
    assert suggestions[0]["rewritten"] in docx_paragraphs
    assert any("B.S. in Computer Science" in paragraph for paragraph in docx_paragraphs)


def test_validation_errors(client, sample_pdf_bytes, sample_jd, monkeypatch):
    bad = client.post(
        "/api/analyze",
        files={"file": ("fake.pdf", b"not a pdf", "application/pdf")},
        data={"job_description": sample_jd},
    )
    assert bad.status_code == 400
    assert isinstance(bad.json()["detail"], str)

    missing_jd = client.post(
        "/api/analyze",
        files={"file": ("sample.pdf", sample_pdf_bytes, "application/pdf")},
        data={"job_description": ""},
    )
    assert missing_jd.status_code == 422
    assert isinstance(missing_jd.json()["detail"], str)

    monkeypatch.setenv("MAX_FILE_SIZE_MB", "0")
    too_big = _post_files(client, sample_pdf_bytes, sample_jd)
    assert too_big.status_code == 413
    assert isinstance(too_big.json()["detail"], str)


def test_rate_limit_returns_429_with_retry_after(client, sample_pdf_bytes, sample_jd, monkeypatch):
    from app.rate_limit import limiter

    monkeypatch.setenv("RATE_LIMIT_REQUESTS", "2")
    monkeypatch.setenv("RATE_LIMIT_WINDOW_SECONDS", "60")
    limiter.reset()
    assert client.get("/api/health").status_code == 200
    assert _post_files(client, sample_pdf_bytes, sample_jd).status_code == 200
    assert _post_files(client, sample_pdf_bytes, sample_jd).status_code == 200
    limited = _post_files(client, sample_pdf_bytes, sample_jd)
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers
    assert isinstance(limited.json()["detail"], str)
    limiter.reset()


def test_grounding_rejects_hallucinated_facts(sample_pdf_bytes, sample_resume_text, sample_jd):
    from app.pdf_parser import parse_resume_pdf
    from app.rag import chunk_jd, chunk_resume, verify_grounding
    from app.scoring import extract_jd_keywords

    resume = parse_resume_pdf("sample.pdf", "application/pdf", sample_pdf_bytes)
    facts = ResumeFacts.from_text(resume.raw_text)
    jd_keywords = [kw.keyword for kw in extract_jd_keywords(sample_jd)]
    evidence = chunk_resume(resume) + chunk_jd(sample_jd)
    original = "Worked on Python and SQL ETL pipelines that ingest 12,000 events per day from REST APIs into PostgreSQL."

    bad = verify_grounding(
        original,
        "Led Python ETL pipelines at Acme Robotics in 2024, boosting revenue by 77% using Kubernetes.",
        facts,
        jd_keywords,
        evidence,
    )
    assert not bad.ok
    assert any("2024" in v for v in bad.violations)
    assert any("acme robotics" in v.lower() for v in bad.violations)
    assert any("77%" in v for v in bad.violations)

    good = verify_grounding(
        original,
        "Developed Python and SQL ETL pipelines that ingest 12,000 events per day from REST APIs into PostgreSQL using FastAPI.",
        facts,
        jd_keywords,
        evidence,
    )
    assert good.ok
    assert "fastapi" in good.added_terms
