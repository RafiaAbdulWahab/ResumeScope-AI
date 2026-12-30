"""Tests for deterministic ATS scoring, keyword gaps and embeddings."""

from __future__ import annotations

from app.embeddings import DIMENSION, cosine_similarity, embed, embed_many
from app.pdf_parser import parse_resume_pdf
from app.scoring import compute_scores


def _resume(sample_pdf_bytes: bytes, sample_resume_text: str):
    return parse_resume_pdf("sample.pdf", "application/pdf", sample_pdf_bytes)


def test_perfect_match_scores_high(sample_pdf_bytes: bytes, sample_resume_text: str):
    # JD built from the resume's own terms guarantees full keyword coverage.
    jd = (
        "Required Qualifications:\n"
        "Excellent Python and SQL experience with Apache Airflow, FastAPI, PostgreSQL, "
        "AWS, Docker, Tableau, pandas, scikit-learn, pytest, Git, REST APIs, Redis, "
        "JavaScript, Bash, NumPy, Excel and Linux.\n"
        "Experience building data pipelines with strong metrics and cross-functional teams.\n"
    )
    result = compute_scores(_resume(sample_pdf_bytes, sample_resume_text), jd)
    assert 0 <= result.ats_score <= 100
    assert result.ats_score >= 80
    assert result.subscores["keyword_match"] == 100.0
    assert len(result.matched_keywords) >= 10
    assert result.keyword_gaps == []
    for value in result.subscores.values():
        assert 0.0 <= value <= 100.0


def test_missing_keywords_are_sorted_by_importance(sample_pdf_bytes: bytes, sample_resume_text: str):
    jd = (
        "Required Qualifications:\n"
        "- 5+ years of Python and SQL.\n"
        "- Build pipelines with dbt, dbt, dbt and Apache Spark.\n"
        "- Deploy services on Kubernetes and manage Terraform infrastructure.\n"
        "- Experience with Kafka, Snowflake and A/B testing.\n"
    )
    result = compute_scores(_resume(sample_pdf_bytes, sample_resume_text), jd)
    gap_keywords = {g.keyword.lower() for g in result.keyword_gaps}
    assert {"dbt", "kubernetes", "terraform", "apache spark"}.issubset(gap_keywords)
    assert all(g.in_resume is False for g in result.keyword_gaps)
    importances = [g.importance for g in result.keyword_gaps]
    assert importances == sorted(importances, reverse=True)
    assert 0.0 <= result.ats_score <= 100.0


def test_scoring_is_pure_and_bounded(sample_pdf_bytes: bytes, sample_resume_text: str, sample_jd: str):
    resume = _resume(sample_pdf_bytes, sample_resume_text)
    first = compute_scores(resume, sample_jd)
    second = compute_scores(resume, sample_jd)
    assert first == second
    assert 0 <= first.ats_score <= 100
    empty = compute_scores("Short text", "")
    assert 0 <= empty.ats_score <= 100


def test_embeddings_are_deterministic_and_similarity_sensitive():
    a = "Built Python SQL ETL pipelines with Apache Airflow and PostgreSQL"
    b = "Built Python SQL ETL pipelines with Apache Airflow and PostgreSQL!"
    c = "Managed retail store inventory and weekly sales reports"
    va, vb, vc = embed(a), embed(b), embed(c)
    assert len(va) == DIMENSION
    assert va == embed(a)
    assert embed_many([a, b]) == [va, vb]
    assert cosine_similarity(va, vb) > 0.9
    assert cosine_similarity(va, vc) < cosine_similarity(va, vb)
