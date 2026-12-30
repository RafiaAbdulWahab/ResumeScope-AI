# ResumeScope AI

An AI Resume Analyzer & Career Coach with a **cinematic, reversible scroll-scrub landing page** and a **grounded analysis studio**. Built with Next.js (App Router), TypeScript, Tailwind CSS, Framer Motion, GSAP ScrollTrigger, React Three Fiber / Drei, and a Python FastAPI backend.

The core promise: **every suggestion is anchored to the user's real resume experience**. No invented jobs, dates, metrics, or skills.

---

## Quick start

### 1. Backend (FastAPI)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Optional environment variables (all have working defaults):

| Variable | Default | Purpose |
| --- | --- | --- |
| `GOOGLE_API_KEY` | — | Enables Gemini structured JSON (`gemini-2.5-flash`) |
| `OPENAI_API_KEY` | — | Used if no Google key is present (`gpt-4o-mini`) |
| `AI_PROVIDER` | `auto` | `auto`, `gemini`, `openai`, or `offline` |
| `GEMINI_MODEL` / `GEMINI_FALLBACK_MODEL` | `gemini-2.5-flash` / `gemini-2.0-flash` | Model selection |
| `MAX_FILE_SIZE_MB` | `5` | Client and server upload limit |
| `MIN_TEXT_CHARS` | `80` | Minimum extractable text to reject scanned/empty PDFs |
| `RATE_LIMIT_REQUESTS` / `RATE_LIMIT_WINDOW_SECONDS` | `20` / `60` | Per-IP sliding window |
| `TRUST_PROXY` | `false` | Honor `X-Forwarded-For` behind a trusted reverse proxy |
| `USE_SENTENCE_TRANSFORMERS` | `false` | Swap the built-in hashed embeddings for a local ST model |

With no API key — or if the AI provider is unavailable — the backend transparently falls back to a deterministic, RAG-grounded engine (`engine: "offline-fallback"`), so the app always works locally and in CI.

### 2. Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) for the cinematic landing page and [http://localhost:3000/analyze](http://localhost:3000/analyze) for the analysis studio.

Next.js rewrites `/api/:path*` to `BACKEND_INTERNAL_URL` (default `http://localhost:8000`), so the browser talks to a single origin with no CORS friction.

### 3. Tests

```bash
cd backend && python -m pytest -q        # 25 tests: PDF parsing, scoring, grounding, SSE, exports, rate limit
cd frontend && npm run typecheck && npm run build
```

`backend/tests/test_sample_resume.py` generates a real PDF from `backend/sample_data/sample_resume.txt`, posts it through `/api/analyze` and `/api/analyze/stream`, asserts grounded suggestions (no invented years, date ranges, companies, metrics, or skills), and verifies PDF + DOCX export.

### 4. Docker

```bash
docker compose up --build
```

Or build the images individually with `backend/Dockerfile` and `frontend/Dockerfile`. The frontend image runs Next.js standalone as a non-root user; the backend image runs uvicorn as `appuser`.

---

## Architecture

```mermaid
flowchart LR
  subgraph Browser
    L["Landing page<br/>GSAP ScrollTrigger + R3F/Drei"]
    A["Analysis Studio<br/>Dropzone + JD + SSE reader"]
  end
  subgraph Next["Next.js server"]
    RW["/api/:path* rewrite"]
  end
  subgraph API["FastAPI backend"]
    V["PDF validation<br/>pdfplumber"]
    E["Section chunking<br/>+ embeddings"]
    SC["Deterministic ATS<br/>scoring"]
    RAG["RAG retrieval<br/>+ grounding guard"]
    AI["Gemini / OpenAI<br/>structured JSON"]
    MG["Merge + validate"]
    SSE["SSE stream"]
    EX["PDF / DOCX export"]
  end

  L --> A
  A --> RW --> V
  V --> E
  E --> SC
  E --> RAG --> AI --> MG
  SC --> MG
  MG --> SSE --> A
  MG --> EX --> A
```

---

## Real-time flow

### Cinematic landing page (7 reversible scenes)

A single pinned viewport holds a React Three Fiber canvas (`ResumeStage`) and seven DOM overlay layers (`SceneOverlays`). GSAP `ScrollTrigger` scrubs one timeline across `800svh`; every tween uses explicit `fromTo` values and `immediateRender: false`, so **scrolling back up reverses every scene deterministically**, even after jumping via the progress HUD.

The timeline writes into a plain `ScrollState` ref rather than React state per frame. `useFrame` inside the 3D scene reads that ref to drive the paper card's slide-in reveal, scanning laser, camera zoom, and final rotation with zero React re-renders. Timeline `onUpdate` syncs the ATS score ring and scan readouts; HUD scene changes only update React state when the integer scene index changes.

| Scene | Visual |
| --- | --- |
| 1 | 3D resume card floating under a warm spotlight |
| 2 | Dramatic slide-in reveal + cyan scanning laser and extraction telemetry |
| 3 | Camera zoom into macro resume bullets with outcome highlight |
| 4 | ATS score ring counting up smoothly (with subscore bars) |
| 5 | Keyword gap chips: what the JD asks for vs. what is missing |
| 6 | AI suggestion appearing word by word with evidence line |
| 7 | Final document rotation + upload CTA |

Art direction: obsidian `#07080c`, soft radial spotlight, vignette, animated film grain, hairline typography, and minimal copy anchored to the side/bottom so it never covers the document.

**Accessibility & fallbacks:** `prefers-reduced-motion: reduce` disables ScrollTrigger scrubbing and unmounts the 3D canvas entirely, rendering seven static SVG scenes (`public/scenes/scene-1.svg` … `scene-7.svg`) with the same content and a sticky jump HUD. The 3D model has a Suspense/loading skeleton (`useProgress`), a React error boundary with a static document fallback, and local Draco decoders so no CDN is required.

### Live analysis streaming

`POST /api/analyze/stream` emits Server-Sent Events over `multipart/form-data`:

1. `status` — pipeline stage (`parsing`, `embedding`, `scoring`, `generating`, `streaming`)
2. `result` — structured JSON with `ats_score`, `subscores`, `keyword_gaps`, `matched_keywords`, `improved_resume`, `engine`
3. `suggestion` — one event **per word** (`index`, `id`, `token`, `section`, `original`, `rewritten`, `first`) so the UI types each grounded rewrite as it arrives
4. `done` / `error` — completion or actionable error

The frontend reads the stream with `fetch` + `ReadableStream` (necessary because `EventSource` cannot POST multipart forms), supports Cancel via `AbortController`, and provides loading, validation, rate-limit, and retry fallbacks.

---

## RAG & anti-hallucination flow

1. **Validation & parsing** — client checks `.pdf`, MIME, `%PDF-` magic, and 5 MB; server repeats all checks, then extracts text with `pdfplumber` and rejects unreadable/scanned PDFs (< 80 characters).
2. **Section chunking** — extracted text is split into `summary`, `experience`, `skills`, `education`, and `projects/other` chunks with heading/bullet heuristics.
3. **Embeddings** — each resume chunk and each job-description requirement phrase is embedded into a 384-dim deterministic hashed word/character n-gram vector with cosine similarity (offline-safe, no model download; optionally swap in `sentence-transformers` with `USE_SENTENCE_TRANSFORMERS=true`).
4. **Retrieval** — for every gap or bullet to rewrite, the top-k most similar resume chunks are retrieved and passed to the AI as **the only permitted evidence**.
5. **Structured generation** — Gemini/OpenAI returns strict JSON (`ats_score`, `subscores`, `keyword_gaps`, `suggestions`, `improved_resume`). Deterministic ATS scoring is always computed alongside it and used to validate/merge the AI result.
6. **Grounding guard** (`app/rag.py`) — before any suggestion reaches the client, it verifies that a rewrite introduces **no new years, date ranges, companies/organizations, or metrics**, and that any newly introduced technical skill appears in the resume *and* in the retrieved evidence. Failing suggestions are dropped; `grounded_in` carries the evidence snippets for transparency.
7. **Export** — `improved_resume` is assembled exclusively from grounded rewrites and original untouched lines; `/api/export` renders it to PDF (`reportlab`) or DOCX (`python-docx`).

---

## 3D asset pipeline (copy → compress → use)

The source GLB is **never modified**:

- Original master: `frontend/assets/original/resume-card.glb` (SHA-256 recorded in `frontend/assets/original/SHA256SUMS.txt`).
- `frontend/scripts/compress-glb.mjs` verifies the original hash, copies the file to `frontend/.cache/resume-card-copy.glb`, runs `@gltf-transform/cli draco` **only on the copy**, and writes `frontend/public/models/resume-card.glb` (83,336 B → 16,440 B, **80.3% smaller**), plus offline Draco decoders in `frontend/public/draco/`. It re-verifies the original hash afterwards.
- Regenerate with `cd frontend/scripts && npm install && node compress-glb.mjs`.

---

## API summary

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Service status and active AI engine |
| `POST` | `/api/analyze` | `multipart/form-data` (`file`, `job_description`) → full `AnalysisResult` JSON |
| `POST` | `/api/analyze/stream` | Same input → SSE events `status`, `result`, `suggestion`, `done`, `error` |
| `POST` | `/api/export` | `{"content", "format": "pdf" \| "docx", "filename"}` → binary download |

Errors return `{"detail": "..."}` with 400 (invalid/unreadable PDF), 413 (too large), 422 (validation), or 429 (rate limited, with `Retry-After`).
