# ResumeScope AI

An AI Resume Analyzer & Career Coach with a **cinematic, reversible scroll-scrub landing page** and a **grounded analysis studio**. Built with Next.js (App Router), TypeScript, Tailwind CSS, Framer Motion, GSAP ScrollTrigger, an HTML5 canvas frame sequence, and a Python FastAPI backend.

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
cd backend && python -m pytest -q        # 28 tests: PDF parsing, (cid:127) cleanup, section-aware rewrites, scoring, grounding, SSE, exports, rate limit
cd frontend && npm run typecheck && npm run build
```

`backend/tests/test_sample_resume.py` generates a real PDF from `backend/sample_data/sample_resume.txt`, posts it through `/api/analyze` and `/api/analyze/stream`, asserts grounded suggestions (no invented years, date ranges, companies, metrics, or skills), and verifies PDF + DOCX export. `backend/tests/test_pdf_parser.py` covers `(cid:127)` PDF bullet-artifact sanitization end to end, and `backend/tests/test_ai_client.py` covers upgraded section-aware bullet rewrites (work/impact bullets only, no robotic suffixes).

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
    L["Landing Scene Scrub"]
    A["Analysis Studio"]
  end
  subgraph Next["Next.js Proxy"]
    RW["API Rewrite"]
  end
  subgraph API["FastAPI Backend"]
    V["PDF Validation"]
    E["Section Chunking and Embeddings"]
    SC["Deterministic ATS Scoring"]
    RAG["RAG Retrieval and Grounding"]
    AI["Gemini or OpenAI JSON"]
    MG["Merge and Validate"]
    SSE["SSE Stream"]
    EX["PDF and DOCX Export"]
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

### Cinematic landing page (5 reversible scenes)

`LandingExperience.tsx` pins a full-viewport sticky stage over a `~500vh` scroll area and registers GSAP `ScrollTrigger` with `scrub: 0.6`. Scroll progress maps directly to a frame index and a scene index (`frontend/src/lib/landing.ts`), so **scrolling back up reverses every scene and frame deterministically**. Shared scene data, boundaries (`0.18`, `0.48`, `0.72`, `0.88`), and easing helpers live in `frontend/src/lib/landing.ts`.

- **`FrameCanvas.tsx`** preloads all 96 JPEG frames (`public/frames/frame_0001.jpg`–`frame_0096.jpg`) sequentially and draws the current frame on a full-viewport 2D canvas with object-cover aspect math, `devicePixelRatio` scaling, and resize handling. A small top indicator shows preload progress until all 96 frames are ready.
- **`SceneOverlays.tsx`** renders the five DOM story layers keyed to scroll progress, keeping copy anchored to the sides/bottom so the central frame stays unobstructed.
- **`ProgressHUD.tsx`** (with `TopNav.tsx`) displays the persistent navbar and the `01`–`05` scene indicator plus a thin progress bar.

| Scene | Label | Visual |
| --- | --- | --- |
| 1 | Signal | Hero headline "Every resume has a signal." with a scroll cue |
| 2 | Live Scan | "Read line by line. Zero guesswork." with a parsing and RAG indexing pill |
| 3 | Neural Network | ATS score ring counting from 62 to 94 plus keyword coverage badges |
| 4 | Rewrite | Weak bullet fading into a grounded, metric-led rewrite |
| 5 | Begin | Final "Make every line count." headline and `/analyze` upload CTA |

Art direction: obsidian `#060608`, soft radial spotlight, subtle vignette, animated film grain, amber-to-cyan accents, hairline typography, and minimal copy.

**Accessibility & fallbacks:** when `prefers-reduced-motion: reduce` is set, `LandingExperience.tsx` skips ScrollTrigger entirely and renders `ReducedMotionScenes.tsx`: the static `public/frames/frame_0048.jpg` as a full-viewport image plus the same five scenes' copy stacked as normal scrollable sections and the `/analyze` CTA.

### Live analysis streaming

`POST /api/analyze/stream` emits Server-Sent Events over `multipart/form-data`:

1. `status` — pipeline stage (`validating`, `grounding` from the API; the UI maps these onto its `parsing`, `embedding`, `scoring`, `generating`, and `streaming` progress phases)
2. `result` — structured JSON with `ats_score`, `subscores`, `keyword_gaps`, `matched_keywords`, `suggestions`, `improved_resume`, `engine`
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

## Legacy 3D asset pipeline (assets retained, unused by the current landing)

The landing page now uses the 96-frame JPEG canvas sequence above. The earlier GLB/Draco assets and compression script remain in the repo and are documented here for reference; the source GLB is **never modified**:

- Original master: `frontend/assets/original/resume-card.glb` (SHA-256 recorded in `frontend/assets/original/SHA256SUMS.txt`).
- `frontend/scripts/compress-glb.mjs` verifies the original hash, copies the file to `frontend/.cache/resume-card-copy.glb`, runs `@gltf-transform/cli draco` **only on the copy**, and writes `frontend/public/models/resume-card.glb` (83,336 B → 16,440 B, **80.3% smaller**), plus offline Draco decoders in `frontend/public/draco/`. It re-verifies the original hash afterwards.
- Regenerate with `cd frontend/scripts && npm install && node compress-glb.mjs`.

---

## API summary

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` (alias: `/health`) | Service status and active AI engine |
| `POST` | `/api/analyze` | `multipart/form-data` (`file`, `job_description`) → full `AnalysisResult` JSON |
| `POST` | `/api/analyze/stream` | Same input → SSE events `status`, `result`, `suggestion`, `done`, `error` |
| `POST` | `/api/export` | `{"content", "format": "pdf" \| "docx", "filename"}` → binary download |

Errors return `{"detail": "..."}` with 400 (invalid/unreadable PDF), 413 (too large), 422 (validation), or 429 (rate limited, with `Retry-After`).
