"""Tests for AI/JSON merge, grounding enforcement and suggestion streaming."""

from __future__ import annotations

import asyncio

from app.ai_client import _merge_ai_result, generate_analysis, stream_suggestions
from app.pdf_parser import parse_resume_pdf
from app.scoring import compute_scores
from app.schemas import Suggestion
from tests.conftest import make_pdf_text

WEB_DESIGNER_PDF_TEXT = """Ayesha Khan
Web Designer | Karachi, Pakistan
ayesha@example.com | linkedin.com/in/ayeshakhan
PROFESSIONAL SUMMARY
Web designer with 3 years of experience building responsive websites and interfaces.
EXPERIENCE
Web Designer | Studio Pixel | Jan 2022 - Present
(cid:127) Worked on designing responsive websites and interfaces for 20+ clients using Figma and React.
(cid:127) Responsible for maintaining design systems and improving page load times across web apps.
(cid:127) Helped with creating wireframes and mockups in Figma for stakeholder review.
EDUCATION
(cid:127) B.Com Part 1, Govt. Degree College for Women, Block M, Karachi - in progress
LANGUAGES
(cid:127) English: Professional working proficiency
(cid:127) Roman Urdu: Fluent reading and writing, conversational speaking
SKILLS
(cid:127) Designed landing pages in Figma and collaborated with developers to ship responsive UI.
"""

WEB_DESIGNER_JD = (
    "We are hiring a Web Designer with strong Figma, UI/UX, React, AI, and responsive "
    "web design skills. Required: design websites and interfaces, wireframes, design systems, "
    "accessibility, and collaboration with engineers."
)


def _web_designer_resume():
    return parse_resume_pdf(
        "web_designer.pdf", "application/pdf", make_pdf_text(WEB_DESIGNER_PDF_TEXT)
    )


def test_ai_merge_rejects_hallucinated_suggestions(sample_pdf_bytes, sample_jd):
    resume = parse_resume_pdf("sample_resume.pdf", "application/pdf", sample_pdf_bytes)
    deterministic = compute_scores(resume, sample_jd)
    original = "Built FastAPI services for internal data access used by 40 analysts across finance and operations."
    grounded = original.replace("Built ", "Engineered ").rstrip(".") + " using Docker."
    payload = {
        "ats_score": 91.5,
        "subscores": {"keyword_match": 80.0, "impact": 95.0, "format": 100.0, "clarity": 90.0},
        "keyword_gaps": [{"keyword": "dbt", "importance": 0.9, "category": "technical", "in_resume": False}],
        "matched_keywords": ["Python", "SQL"],
        "suggestions": [
            {
                "id": "ai-1",
                "section": "experience",
                "original": original,
                "rewritten": grounded,
                "rationale": "Stronger verb with grounded Docker evidence.",
            },
            {
                "id": "ai-2",
                "section": "experience",
                "original": original,
                "rewritten": "Built FastAPI services at Acme Robotics in 2024 using Kubernetes.",
                "rationale": "Hallucinated company, year and skill.",
            },
        ],
        "improved_resume": "Completely fabricated resume text for Acme Robotics in 2024.",
    }
    result = _merge_ai_result(payload, resume, sample_jd, deterministic, "test-id", "gemini")
    assert result is not None
    assert result.engine == "gemini"
    assert result.ats_score == 91.5
    assert grounded in result.improved_resume
    assert "Acme Robotics" not in result.improved_resume
    assert "in 2024" not in result.improved_resume
    assert result.suggestions
    grounded_suggestion = next(s for s in result.suggestions if s.id == "ai-1")
    assert grounded_suggestion.rewritten == grounded
    assert "docker" in grounded_suggestion.added_terms
    assert grounded_suggestion.grounded_in


def test_ai_merge_falls_back_for_invalid_score(sample_pdf_bytes, sample_jd):
    resume = parse_resume_pdf("sample_resume.pdf", "application/pdf", sample_pdf_bytes)
    deterministic = compute_scores(resume, sample_jd)
    result = _merge_ai_result(
        {"ats_score": "not-a-number", "subscores": {"keyword_match": 999}},
        resume,
        sample_jd,
        deterministic,
        "test-id-2",
        "openai",
    )
    assert result is not None
    assert result.engine == "openai"
    assert result.ats_score == deterministic.ats_score
    assert result.subscores.keyword_match == deterministic.subscores["keyword_match"]
    assert result.suggestions


def test_stream_suggestions_yields_word_tokens():
    suggestions = [
        Suggestion(
            id="sug-1",
            section="experience",
            original="Worked on ETL pipelines.",
            rewritten="Developed ETL pipelines.",
        )
    ]

    async def collect():
        return [item async for item in stream_suggestions(suggestions)]

    items = asyncio.run(collect())
    assert len(items) == 3
    assert all(item[0] == 0 and item[1] == "sug-1" for item in items)
    assert [item[3] for item in items] == [True, False, False]
    assert "".join(item[2] for item in items) == "Developed ETL pipelines."
    assert items[0][4]["section"] == "experience"
    assert items[0][4]["original"] == "Worked on ETL pipelines."


def test_rewrites_skip_education_and_languages(offline_env):
    """Offline fallback improves only work/impact bullets, never education or languages."""
    resume = _web_designer_resume()
    analysis = generate_analysis(resume, WEB_DESIGNER_JD)

    assert analysis.suggestions
    assert all(s.section in {"experience", "projects", "summary", "skills"} for s in analysis.suggestions)
    assert not any(", leveraging " in s.rewritten or ", using ai." in s.rewritten.lower() for s in analysis.suggestions)
    assert len({s.rewritten for s in analysis.suggestions}) == len(analysis.suggestions)
    assert any(s.rewritten.startswith("Designed ") for s in analysis.suggestions)

    for line in resume.raw_text.splitlines():
        if "B.Com" in line or "proficiency" in line or "Roman Urdu" in line:
            assert line in analysis.improved_resume
    assert "Worked on designing responsive websites" not in analysis.improved_resume
    assert "Designed responsive websites and interfaces for 20+ clients" in analysis.improved_resume


def test_ai_merge_rejects_education_and_boilerplate_suffix():
    """Gemini payload validation drops education/language and robotic suffix rewrites."""
    resume = _web_designer_resume()
    deterministic = compute_scores(resume, WEB_DESIGNER_JD)
    education = "B.Com Part 1, Govt. Degree College for Women, Block M, Karachi - in progress"
    language = "English: Professional working proficiency"
    work = "Worked on designing responsive websites and interfaces for 20+ clients using Figma and React."
    robotic = "Responsible for maintaining design systems and improving page load times across web apps."

    payload = {
        "ats_score": 84.0,
        "subscores": {"keyword_match": 80.0, "impact": 82.0, "format": 90.0, "clarity": 88.0},
        "suggestions": [
            {"id": "ai-edu", "section": "education", "original": education, "rewritten": education + ", leveraging AI."},
            {"id": "ai-lang", "section": "other", "original": language, "rewritten": language + ", leveraging AI."},
            {"id": "ai-robotic", "section": "experience", "original": robotic, "rewritten": robotic + ", leveraging AI."},
            {
                "id": "ai-work",
                "section": "experience",
                "original": work,
                "rewritten": "Designed responsive websites and interfaces for 20+ clients using Figma and React.",
                "rationale": "Lead with a direct action verb.",
            },
        ],
    }

    result = _merge_ai_result(payload, resume, WEB_DESIGNER_JD, deterministic, "test-id", "gemini")
    assert result is not None
    assert any(s.id == "ai-work" for s in result.suggestions)
    assert all(s.section in {"experience", "projects", "summary", "skills"} for s in result.suggestions)
    assert not any(", leveraging AI." in s.rewritten for s in result.suggestions)
    assert ", leveraging AI." not in result.improved_resume
    assert education in result.improved_resume
    assert language in result.improved_resume
