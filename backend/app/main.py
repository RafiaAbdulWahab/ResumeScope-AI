"""FastAPI application for ResumeScope AI."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import AsyncIterator

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse

from app.ai_client import generate_analysis, stream_suggestions
from app.config import settings
from app.exporter import export_resume
from app.pdf_parser import ResumeParseError, parse_resume_pdf
from app.rate_limit import rate_limit_dependency
from app.schemas import AnalysisResult, ExportRequest

logger = logging.getLogger(__name__)

app = FastAPI(
    title="ResumeScope AI",
    description="AI Resume Analyzer & Career Coach with RAG-grounded suggestions",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def _validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    messages = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", []) if part != "body")
        msg = err.get("msg", "Invalid value")
        messages.append(f"{loc}: {msg}" if loc else msg)
    return JSONResponse(status_code=422, content={"detail": "; ".join(messages) or "Invalid request"})


@app.exception_handler(ResumeParseError)
async def _parse_error_handler(_request: Request, exc: ResumeParseError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _read_and_parse(file: UploadFile, job_description: str):
    jd = (job_description or "").strip()
    if len(jd) < 10:
        raise HTTPException(status_code=422, detail="job_description must contain at least 10 characters.")
    max_bytes = settings.max_file_size_bytes
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        limit_mb = max_bytes / (1024 * 1024)
        raise ResumeParseError(f"File is too large. Maximum allowed size is {limit_mb:g} MB.", 413)
    return parse_resume_pdf(file.filename or "", file.content_type, data), jd


@app.get("/api/health")
@app.get("/health", include_in_schema=False)
async def health() -> dict[str, str]:
    return {"status": "ok", "engine": settings.ai_provider, "service": "ResumeScope AI"}


@app.post("/api/analyze", response_model=AnalysisResult)
async def analyze(
    file: UploadFile = File(...),
    job_description: str = Form(...),
    _rate_limit: None = Depends(rate_limit_dependency),
) -> AnalysisResult:
    resume_sections, jd = await _read_and_parse(file, job_description)
    try:
        return await asyncio.to_thread(generate_analysis, resume_sections, jd)
    except Exception as exc:
        logger.exception("Analysis failed")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {exc}") from exc


@app.post("/api/analyze/stream")
async def analyze_stream(
    request: Request,
    file: UploadFile = File(...),
    job_description: str = Form(...),
    _rate_limit: None = Depends(rate_limit_dependency),
) -> StreamingResponse:
    resume_sections, jd = await _read_and_parse(file, job_description)

    async def event_stream() -> AsyncIterator[str]:
        try:
            yield _sse("status", {"stage": "validating", "message": "Resume validated. Extracting ATS signals..."})
            result = await asyncio.to_thread(generate_analysis, resume_sections, jd)
            yield _sse("status", {"stage": "grounding", "message": "Suggestions grounded in resume evidence."})
            yield _sse("result", result.model_dump())
            async for index, suggestion_id, token, first, meta in stream_suggestions(result.suggestions):
                if await request.is_disconnected():
                    return
                payload: dict = {
                    "index": index,
                    "id": suggestion_id,
                    "token": token,
                    "first": first,
                    **meta,
                }
                yield _sse("suggestion", payload)
            yield _sse("done", {"analysis_id": result.analysis_id, "total_suggestions": len(result.suggestions)})
        except asyncio.CancelledError:
            # Client disconnected; stop cleanly without emitting an error event.
            return
        except Exception as exc:
            logger.exception("Streaming analysis failed")
            yield _sse("error", {"detail": str(exc) or "Unexpected error during analysis"})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/export")
async def export(payload: ExportRequest) -> Response:
    try:
        data, media_type, filename = export_resume(payload.content, payload.format, payload.filename)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Export failed")
        raise HTTPException(status_code=500, detail=f"Export failed: {exc}") from exc
    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
