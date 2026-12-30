"""Tests for per-IP sliding-window rate limiting and proxy header handling."""

from __future__ import annotations

from fastapi import Request

from app.rate_limit import SlidingWindowLimiter, client_ip, rate_limit_dependency


def _request(ip: str, forwarded: str | None = None) -> Request:
    scope = {"type": "http", "client": (ip, 12345), "headers": []}
    if forwarded is not None:
        scope["headers"].append((b"x-forwarded-for", forwarded.encode()))
    return Request(scope)


def test_sliding_window_per_key(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_REQUESTS", "2")
    monkeypatch.setenv("RATE_LIMIT_WINDOW_SECONDS", "60")
    limiter = SlidingWindowLimiter()
    assert limiter.allow("1.1.1.1")[0] is True
    assert limiter.allow("1.1.1.1")[0] is True
    allowed, retry_after = limiter.allow("1.1.1.1")
    assert allowed is False
    assert 0 < retry_after <= 60
    # Independent IP is not affected.
    assert limiter.allow("2.2.2.2")[0] is True


def test_trust_proxy_controls_forwarded_for(monkeypatch):
    request = _request("10.0.0.1", forwarded="203.0.113.7, 10.0.0.1")
    monkeypatch.setenv("TRUST_PROXY", "false")
    assert client_ip(request) == "10.0.0.1"
    monkeypatch.setenv("TRUST_PROXY", "true")
    assert client_ip(request) == "203.0.113.7"


def test_dependency_raises_429_with_retry_after(monkeypatch):
    from fastapi import HTTPException

    from app.rate_limit import limiter

    monkeypatch.setenv("RATE_LIMIT_REQUESTS", "1")
    monkeypatch.setenv("TRUST_PROXY", "true")
    limiter.reset()
    rate_limit_dependency(_request("10.0.0.1", forwarded="198.51.100.9"))
    try:
        rate_limit_dependency(_request("10.0.0.1", forwarded="198.51.100.9"))
    except HTTPException as exc:
        assert exc.status_code == 429
        assert int(exc.headers["Retry-After"]) >= 1
        assert "detail" in exc.detail or isinstance(exc.detail, str)
    else:
        raise AssertionError("Expected HTTPException 429")
    finally:
        limiter.reset()
