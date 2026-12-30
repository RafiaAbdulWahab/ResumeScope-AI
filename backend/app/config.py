"""Runtime configuration loaded from environment variables.

Settings are resolved dynamically from ``os.environ`` so tests and deployments can
override them without restarting a process or rebuilding a settings object.
"""

from __future__ import annotations

import os
from typing import Literal

EngineName = Literal["gemini", "openai", "offline-fallback"]
ProviderName = Literal["auto", "gemini", "openai", "offline"]


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _list(name: str, default: list[str]) -> list[str]:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return list(default)
    return [part.strip() for part in raw.split(",") if part.strip()]


class Settings:
    """Environment-backed settings with sane defaults for local development."""

    MAX_FILE_SIZE_MB: int = 5
    MIN_TEXT_CHARS: int = 80
    RATE_LIMIT_REQUESTS: int = 20
    RATE_LIMIT_WINDOW_SECONDS: int = 60
    TRUST_PROXY: bool = False
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ]
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_FALLBACK_MODEL: str = "gemini-2.0-flash"
    OPENAI_MODEL: str = "gpt-4o-mini"
    AI_TIMEOUT_SECONDS: int = 25
    USE_SENTENCE_TRANSFORMERS: bool = False

    def _env_int(self, name: str, default: int) -> int:
        return _int(name, default)

    def _env_bool(self, name: str, default: bool) -> bool:
        return _bool(name, default)

    @property
    def max_file_size_bytes(self) -> int:
        return self._env_int("MAX_FILE_SIZE_MB", self.MAX_FILE_SIZE_MB) * 1024 * 1024

    @property
    def min_text_chars(self) -> int:
        return self._env_int("MIN_TEXT_CHARS", self.MIN_TEXT_CHARS)

    @property
    def rate_limit_requests(self) -> int:
        return self._env_int("RATE_LIMIT_REQUESTS", self.RATE_LIMIT_REQUESTS)

    @property
    def rate_limit_window_seconds(self) -> int:
        return self._env_int("RATE_LIMIT_WINDOW_SECONDS", self.RATE_LIMIT_WINDOW_SECONDS)

    @property
    def trust_proxy(self) -> bool:
        return self._env_bool("TRUST_PROXY", self.TRUST_PROXY)

    @property
    def cors_origins(self) -> list[str]:
        return _list("CORS_ORIGINS", self.CORS_ORIGINS)

    @property
    def gemini_model(self) -> str:
        return os.environ.get("GEMINI_MODEL", self.GEMINI_MODEL) or self.GEMINI_MODEL

    @property
    def gemini_fallback_model(self) -> str:
        return os.environ.get("GEMINI_FALLBACK_MODEL", self.GEMINI_FALLBACK_MODEL) or self.GEMINI_FALLBACK_MODEL

    @property
    def openai_model(self) -> str:
        return os.environ.get("OPENAI_MODEL", self.OPENAI_MODEL) or self.OPENAI_MODEL

    @property
    def ai_timeout_seconds(self) -> int:
        return self._env_int("AI_TIMEOUT_SECONDS", self.AI_TIMEOUT_SECONDS)

    @property
    def use_sentence_transformers(self) -> bool:
        return self._env_bool("USE_SENTENCE_TRANSFORMERS", self.USE_SENTENCE_TRANSFORMERS)

    @property
    def google_api_key(self) -> str:
        return os.environ.get("GOOGLE_API_KEY", "").strip()

    @property
    def openai_api_key(self) -> str:
        return os.environ.get("OPENAI_API_KEY", "").strip()

    @property
    def ai_provider(self) -> ProviderName:
        """Auto-detect provider, or honor an explicit AI_PROVIDER override."""
        explicit = os.environ.get("AI_PROVIDER", "auto").strip().lower()
        if explicit in {"offline", "offline-fallback", "none"}:
            return "offline"
        if explicit == "gemini":
            return "gemini" if self.google_api_key else "offline"
        if explicit == "openai":
            return "openai" if self.openai_api_key else "offline"
        if self.google_api_key:
            return "gemini"
        if self.openai_api_key:
            return "openai"
        return "offline"


settings = Settings()
