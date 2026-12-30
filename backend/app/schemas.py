"""Strict Pydantic models for the public API contract."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.text_cleaning import sanitize_extracted_text


class StrictModel(BaseModel):
    """Base model that rejects unknown fields and coerces nothing implicitly."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class KeywordGap(StrictModel):
    keyword: str = Field(min_length=1, max_length=120)
    importance: float = Field(ge=0.0, le=1.0)
    category: str = Field(min_length=1, max_length=40)
    in_resume: bool = False

    @field_validator("category")
    @classmethod
    def _check_category(cls, value: str) -> str:
        allowed = {"technical", "tool", "domain", "role", "soft", "keyword"}
        return value if value in allowed else "keyword"


class Subscores(StrictModel):
    keyword_match: float = Field(ge=0.0, le=100.0)
    impact: float = Field(ge=0.0, le=100.0)
    format: float = Field(ge=0.0, le=100.0)
    clarity: float = Field(ge=0.0, le=100.0)


class Suggestion(StrictModel):
    id: str = Field(min_length=1, max_length=64)
    section: str = Field(min_length=1, max_length=80)
    original: str = Field(min_length=1, max_length=2000)
    rewritten: str = Field(min_length=1, max_length=2000)
    rationale: str = Field(default="", max_length=1000)
    grounded_in: list[str] = Field(default_factory=list)
    added_terms: list[str] = Field(default_factory=list)


class AnalysisResult(StrictModel):
    analysis_id: str = Field(min_length=1)
    ats_score: float = Field(ge=0.0, le=100.0)
    subscores: Subscores
    keyword_gaps: list[KeywordGap] = Field(default_factory=list)
    matched_keywords: list[str] = Field(default_factory=list)
    suggestions: list[Suggestion] = Field(default_factory=list)
    improved_resume: str = ""
    engine: Literal["gemini", "openai", "offline-fallback"] = "offline-fallback"
    resume_name: str = ""


class ExportRequest(StrictModel):
    content: str = Field(min_length=1, max_length=200_000)
    format: Literal["pdf", "docx"]
    filename: str = Field(default="improved_resume", max_length=200)


class ResumeSections(StrictModel):
    """Parsed resume representation passed between parser, RAG, scoring and AI."""

    raw_text: str
    sections: dict[str, str] = Field(default_factory=dict)
    bullets: list[dict[str, str]] = Field(default_factory=list)
    filename: str = ""

    @field_validator("raw_text")
    @classmethod
    def _clean_raw_text(cls, value: str) -> str:
        return sanitize_extracted_text(value)

    @field_validator("sections")
    @classmethod
    def _clean_sections(cls, value: dict[str, str]) -> dict[str, str]:
        return {name: sanitize_extracted_text(content) for name, content in value.items()}

    @field_validator("bullets")
    @classmethod
    def _clean_bullets(cls, value: list[dict[str, str]]) -> list[dict[str, str]]:
        return [
            {**bullet, "text": sanitize_extracted_text(bullet.get("text", ""), bullet_prefix="")}
            for bullet in value
        ]
