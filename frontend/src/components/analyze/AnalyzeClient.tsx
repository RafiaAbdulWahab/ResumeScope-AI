'use client';

import { useCallback, useRef, useState } from 'react';
import Link from 'next/link';
import { AnimatePresence, motion } from 'framer-motion';
import { ArrowLeft, AlertTriangle, Loader2, RotateCcw, Sparkles } from 'lucide-react';
import { analyzeResumeStream, ApiError } from '@/lib/api';
import { AnalysisResult, StreamStatus, StreamSuggestionToken, Suggestion } from '@/lib/types';
import { FileDropzone } from './FileDropzone';
import { JobDescriptionBox } from './JobDescriptionBox';
import { ScoreRing } from './ScoreRing';
import { KeywordGapList } from './KeywordGapList';
import { StreamedSuggestions } from './StreamedSuggestions';
import { ExportControls } from './ExportControls';

type Phase = 'idle' | 'submitting' | 'streaming' | 'complete' | 'error';

const PIPELINE = [
  { stage: 'parsing', label: 'Parsing PDF' },
  { stage: 'embedding', label: 'Embedding & RAG' },
  { stage: 'scoring', label: 'ATS scoring' },
  { stage: 'generating', label: 'Grounded rewrites' },
];

export function AnalyzeClient() {
  const [file, setFile] = useState<File | null>(null);
  const [jd, setJd] = useState('');
  const [fileError, setFileError] = useState<string | null>(null);
  const [jdError, setJdError] = useState<string | null>(null);
  const [phase, setPhase] = useState<Phase>('idle');
  const [status, setStatus] = useState<StreamStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [streamed, setStreamed] = useState<Suggestion[]>([]);
  const [activeToken, setActiveToken] = useState<StreamSuggestionToken | null>(null);
  const [done, setDone] = useState(false);
  const controllerRef = useRef<AbortController | null>(null);

  const runAnalysis = useCallback(
    async (resumeFile: File, jobDescription: string) => {
      controllerRef.current?.abort();
      const controller = new AbortController();
      controllerRef.current = controller;

      setPhase('submitting');
      setError(null);
      setResult(null);
      setStreamed([]);
      setActiveToken(null);
      setDone(false);
      setStatus({ stage: 'parsing', message: 'Uploading your resume…' });

      try {
        await analyzeResumeStream(
          resumeFile,
          jobDescription,
          {
            onStatus: (s) => {
              setStatus(s);
              if (s.stage === 'streaming') setPhase('streaming');
            },
            onResult: (r) => {
              setResult(r);
              setPhase('streaming');
            },
            onSuggestionToken: (t) => {
              setPhase('streaming');
              setActiveToken(t);
              setStreamed((prev) => {
                const next = [...prev];
                if (t.first || !next[t.index]) {
                  next[t.index] = {
                    id: t.id,
                    section: t.section,
                    original: t.original,
                    rewritten: t.token,
                    rationale: '',
                    grounded_in: [],
                    added_terms: [],
                  };
                } else {
                  const current = next[t.index];
                  next[t.index] = {
                    ...current,
                    rewritten: current.rewritten + t.token,
                  };
                }
                return next;
              });
            },
            onDone: () => {
              setDone(true);
              setActiveToken(null);
              setPhase('complete');
            },
            onError: (message) => {
              setError(message);
              setPhase('error');
            },
          },
          controller.signal,
        );
      } catch (e) {
        if ((e as Error).name === 'AbortError') return;
        setError(e instanceof ApiError ? e.message : 'Analysis failed. Please try again.');
        setPhase('error');
      }
    },
    [],
  );

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    let valid = true;
    if (!file) {
      setFileError('Please upload a PDF resume first.');
      valid = false;
    }
    if (jd.trim().length < 20) {
      setJdError('Paste at least 20 characters of the target job description.');
      valid = false;
    }
    if (!valid || !file) return;
    setFileError(null);
    setJdError(null);
    void runAnalysis(file, jd.trim());
  };

  const busy = phase === 'submitting' || phase === 'streaming';
  const stageIndex = Math.max(
    0,
    PIPELINE.findIndex((p) => p.stage === status?.stage),
  );

  return (
    <main className="relative min-h-screen bg-obsidian">
      <div className="spotlight pointer-events-none absolute inset-0 opacity-70" />
      <div className="film-grain animate-grain" />

      <div className="relative mx-auto max-w-7xl px-5 pb-24 pt-8 md:px-10">
        <header className="mb-10 flex flex-wrap items-center justify-between gap-4 border-b border-white/10 pb-6">
          <div className="flex items-center gap-4">
            <Link
              href="/"
              className="inline-flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.22em] text-muted transition hover:text-amber"
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Back
            </Link>
            <span className="h-4 w-px bg-white/15" />
            <span className="font-mono text-[11px] uppercase tracking-[0.28em] text-amber">
              ResumeScope AI
            </span>
          </div>
          <span className="font-mono text-[10px] uppercase tracking-[0.2em] text-muted">
            Evidence-grounded analysis
          </span>
        </header>

        <div className="mb-10 max-w-2xl">
          <p className="mb-3 font-mono text-[10px] uppercase tracking-[0.3em] text-amber">
            Analysis studio
          </p>
          <h1 className="font-display text-5xl leading-[0.98] text-paper md:text-6xl">
            Put your resume under the lens.
          </h1>
          <p className="mt-4 text-sm leading-relaxed text-muted">
            We parse your PDF, embed its real sections, retrieve only relevant evidence, and stream
            grounded rewrites — never inventing jobs, dates, or skills.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="grid gap-6 lg:grid-cols-2">
          <div className="panel flex flex-col gap-7 rounded-xl p-6 md:p-8">
            <FileDropzone
              file={file}
              onChange={setFile}
              error={fileError}
              onError={setFileError}
            />
            <div className="h-px bg-white/10" />
            <JobDescriptionBox
              value={jd}
              onChange={(v) => {
                setJd(v);
                if (jdError) setJdError(null);
              }}
              error={jdError}
            />
            <div className="flex flex-wrap items-center justify-between gap-4 pt-1">
              <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-muted/70">
                PDF only · 5 MB max · no data stored
              </p>
              <div className="flex items-center gap-3">
                {busy && (
                  <button
                    type="button"
                    onClick={() => controllerRef.current?.abort()}
                    className="font-mono text-[10px] uppercase tracking-[0.18em] text-muted transition hover:text-paper"
                  >
                    Cancel
                  </button>
                )}
                <button
                  type="submit"
                  disabled={busy}
                  className="inline-flex items-center gap-2.5 rounded-full bg-paper px-6 py-3 text-sm font-medium text-obsidian transition hover:bg-amber disabled:cursor-wait disabled:opacity-60"
                >
                  {busy ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" /> Analyzing…
                    </>
                  ) : (
                    <>
                      <Sparkles className="h-4 w-4" /> Analyze resume
                    </>
                  )}
                </button>
              </div>
            </div>
          </div>

          {/* Results column */}
          <div className="flex flex-col gap-6">
            <AnimatePresence mode="wait">
              {phase === 'idle' && (
                <motion.div
                  key="idle"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  className="panel flex min-h-[420px] flex-col items-center justify-center rounded-xl p-10 text-center"
                >
                  <div className="mb-6 flex h-16 w-16 items-center justify-center rounded-full border border-amber/30 bg-amber/[0.06] text-amber">
                    <Sparkles className="h-6 w-6" />
                  </div>
                  <h2 className="font-display text-3xl text-paper">Awaiting a document</h2>
                  <p className="mt-3 max-w-sm text-sm leading-relaxed text-muted">
                    Add a text-based PDF and a job description to see your ATS score, keyword gaps,
                    and streamed rewrites.
                  </p>
                </motion.div>
              )}

              {(phase === 'submitting' || phase === 'streaming') && (
                <motion.div
                  key="loading"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  className="space-y-6"
                >
                  <div className="panel rounded-xl p-6">
                    <div className="flex items-center gap-3 font-mono text-[11px] uppercase tracking-[0.2em] text-cyan">
                      <Loader2 className="h-4 w-4 animate-spin" />
                      {status?.message || 'Processing…'}
                    </div>
                    <div className="mt-5 grid grid-cols-2 gap-2 sm:grid-cols-4">
                      {PIPELINE.map((p, i) => (
                        <div
                          key={p.stage}
                          className={`rounded border px-2.5 py-2 font-mono text-[9px] uppercase tracking-[0.12em] ${
                            i <= stageIndex
                              ? 'border-cyan/40 bg-cyan/[0.07] text-cyan'
                              : 'border-white/10 bg-white/[0.02] text-muted/50'
                          }`}
                        >
                          {String(i + 1).padStart(2, '0')} {p.label}
                        </div>
                      ))}
                    </div>
                  </div>
                  {result && (
                    <>
                      <ScoreRing score={result.ats_score} subscores={result.subscores} />
                      <KeywordGapList
                        gaps={result.keyword_gaps}
                        matched={result.matched_keywords}
                      />
                      <StreamedSuggestions
                        suggestions={[]}
                        streaming={streamed}
                        activeToken={activeToken}
                        done={false}
                      />
                    </>
                  )}
                </motion.div>
              )}

              {phase === 'error' && (
                <motion.div
                  key="error"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  role="alert"
                  className="panel flex min-h-[300px] flex-col items-center justify-center rounded-xl p-10 text-center"
                >
                  <AlertTriangle className="mb-5 h-8 w-8 text-amber" />
                  <h2 className="font-display text-3xl text-paper">Could not complete analysis</h2>
                  <p className="mt-3 max-w-md text-sm leading-relaxed text-muted">{error}</p>
                  <button
                    type="button"
                    onClick={() => file && jd.trim().length >= 20 && void runAnalysis(file, jd.trim())}
                    className="mt-6 inline-flex items-center gap-2 rounded-full border border-amber/50 px-5 py-2.5 font-mono text-[10px] uppercase tracking-[0.2em] text-amber transition hover:bg-amber/10"
                  >
                    <RotateCcw className="h-3.5 w-3.5" /> Try again
                  </button>
                </motion.div>
              )}

              {phase === 'complete' && result && (
                <motion.div
                  key="complete"
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0 }}
                  className="space-y-6"
                >
                  <div className="flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.2em] text-muted">
                    <span>{result.resume_name}</span>
                    <span className="text-cyan">Engine · {result.engine}</span>
                  </div>
                  <ScoreRing score={result.ats_score} subscores={result.subscores} />
                  <KeywordGapList
                    gaps={result.keyword_gaps}
                    matched={result.matched_keywords}
                  />
                  <StreamedSuggestions
                    suggestions={result.suggestions}
                    streaming={streamed}
                    activeToken={null}
                    done={true}
                  />
                  <ExportControls content={result.improved_resume} />
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </form>
      </div>
    </main>
  );
}
