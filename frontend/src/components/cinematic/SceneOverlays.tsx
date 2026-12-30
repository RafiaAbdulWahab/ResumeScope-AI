'use client';

import Link from 'next/link';
import { ArrowDown } from 'lucide-react';
import {
  SCENES,
  easeInOutCubic,
  sceneIndexAtProgress,
  sceneProgressAt,
} from '@/lib/landing';

const RING_RADIUS = 40;
const RING_CIRCUMFERENCE = 2 * Math.PI * RING_RADIUS;

function ScoreRing({ progress }: { progress: number }) {
  const scene = SCENES[2];
  const t = easeInOutCubic(sceneProgressAt(progress, 2));
  const score = Math.round((scene.scoreStart ?? 0) + ((scene.scoreEnd ?? 0) - (scene.scoreStart ?? 0)) * t);
  const offset = RING_CIRCUMFERENCE * (1 - score / 100);
  return (
    <div className="panel flex items-center gap-4 rounded-md p-4">
      <svg viewBox="0 0 96 96" className="h-14 w-14 shrink-0" aria-hidden="true">
        <circle cx="48" cy="48" r={RING_RADIUS} fill="none" stroke="rgba(234,228,216,0.12)" strokeWidth="4" />
        <circle
          cx="48"
          cy="48"
          r={RING_RADIUS}
          fill="none"
          stroke="url(#scoreRingGradient)"
          strokeWidth="4"
          strokeLinecap="round"
          strokeDasharray={RING_CIRCUMFERENCE}
          strokeDashoffset={offset}
          transform="rotate(-90 48 48)"
        />
        <defs>
          <linearGradient id="scoreRingGradient" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#e7b879" />
            <stop offset="100%" stopColor="#7ee3e0" />
          </linearGradient>
        </defs>
      </svg>
      <div>
        <span className="block font-display text-2xl leading-none text-paper">{score}</span>
        <span className="block font-mono text-[9px] uppercase tracking-[0.22em] text-muted">
          ATS Score
        </span>
      </div>
    </div>
  );
}

function KeywordBadges() {
  return (
    <div className="panel flex flex-col gap-3 rounded-md p-4">
      <span className="font-mono text-[9px] uppercase tracking-[0.24em] text-muted">
        Keyword coverage
      </span>
      <div className="flex flex-wrap gap-2">
        {(SCENES[2].keywords ?? []).map((k) => (
          <span
            key={k}
            className="rounded-full border border-white/15 bg-white/5 px-2.5 py-1 font-mono text-[10px] text-paper/85"
          >
            {k}
          </span>
        ))}
      </div>
    </div>
  );
}

function RewriteCard({ progress }: { progress: number }) {
  const u = sceneProgressAt(progress, 3);
  return (
    <div className="panel max-w-[440px] rounded-md p-5">
      <p
        className="text-sm leading-relaxed text-muted transition-opacity duration-700"
        style={{ opacity: u < 0.5 ? 1 : 0 }}
      >
        {SCENES[3].rewriteWeak}
      </p>
      <p
        className="mt-3 text-sm leading-relaxed text-paper transition-opacity duration-700"
        style={{ opacity: u >= 0.5 ? 1 : 0 }}
      >
        {SCENES[3].rewriteStrong}
      </p>
    </div>
  );
}

export function SceneOverlays({ progress }: { progress: number }) {
  const scene = sceneIndexAtProgress(progress);

  return (
    <div className="pointer-events-none absolute inset-0 z-20">
      {/* ---------- SCENE 0 · HERO (0%–18%) ---------- */}
      <section
        data-scene="0"
        className="absolute inset-0 transition-opacity duration-700"
        style={{ opacity: scene === 0 ? 1 : 0 }}
      >
        <div className="flex h-full items-center px-6 md:px-16 lg:px-24">
          <div className={scene === 0 ? 'scene-copy is-active max-w-[380px]' : 'scene-copy max-w-[380px]'}>
            <p className="mb-4 font-mono text-[10px] uppercase tracking-[0.3em] text-amber">
              {SCENES[0].kicker}
            </p>
            <h1 className="font-display text-5xl leading-[0.98] tracking-tight text-paper md:text-6xl lg:text-7xl">
              {SCENES[0].headline}
            </h1>
            <div className="mt-8 flex items-center gap-3 font-mono text-[10px] uppercase tracking-[0.24em] text-paper/60">
              <ArrowDown className="h-3.5 w-3.5 animate-pulse text-amber" />
              {SCENES[0].cue}
            </div>
          </div>
        </div>
      </section>

      {/* ---------- SCENE 1 · LIVE SCAN (20%–48%) ---------- */}
      <section
        data-scene="1"
        className="absolute inset-0 transition-opacity duration-700"
        style={{ opacity: scene === 1 ? 1 : 0 }}
      >
        <div className="absolute right-4 top-24 md:right-6 lg:right-24">
          <div className="panel rounded-full px-4 py-2">
            <span className="font-mono text-[10px] uppercase tracking-[0.18em] text-cyan">
              {SCENES[1].pill}
            </span>
          </div>
        </div>
        <div className="flex h-full items-center px-6 md:px-16 lg:px-24">
          <div className={scene === 1 ? 'scene-copy is-active max-w-[380px]' : 'scene-copy max-w-[380px]'}>
            <p className="mb-4 font-mono text-[10px] uppercase tracking-[0.3em] text-amber">
              {SCENES[1].kicker}
            </p>
            <h2 className="font-display text-4xl leading-none text-paper md:text-5xl">
              {SCENES[1].headline}
            </h2>
          </div>
        </div>
      </section>

      {/* ---------- SCENE 2 · NEURAL NETWORK (50%–72%) ---------- */}
      <section
        data-scene="2"
        className="absolute inset-0 transition-opacity duration-700"
        style={{ opacity: scene === 2 ? 1 : 0 }}
      >
        <div className="absolute top-24 left-4 md:left-6 lg:left-24">
          <p className="mb-4 font-mono text-[10px] uppercase tracking-[0.3em] text-amber">
            {SCENES[2].kicker}
          </p>
        </div>
        <div className="absolute bottom-24 left-4 md:bottom-28 md:left-6 lg:bottom-28 lg:left-24">
          <ScoreRing progress={progress} />
        </div>
        <div className="absolute bottom-24 right-4 md:right-6 lg:right-24">
          <KeywordBadges />
        </div>
      </section>

      {/* ---------- SCENE 3 · REWRITE (74%–88%) ---------- */}
      <section
        data-scene="3"
        className="absolute inset-0 transition-opacity duration-700"
        style={{ opacity: scene === 3 ? 1 : 0 }}
      >
        <div className="absolute bottom-24 left-4 md:bottom-28 md:left-16 lg:bottom-28 lg:left-24">
          <div className={scene === 3 ? 'scene-copy is-active' : 'scene-copy'}>
            <RewriteCard progress={progress} />
          </div>
        </div>
      </section>

      {/* ---------- SCENE 4 · FINAL HERO (89%–100%) ---------- */}
      <section
        data-scene="4"
        className="absolute inset-0 transition-opacity duration-700"
        style={{ opacity: scene === 4 ? 1 : 0 }}
      >
        <div className="absolute inset-x-0 bottom-0 flex flex-col items-center pb-14">
          <div className={scene === 4 ? 'scene-copy is-active' : 'scene-copy'}>
            <h2 className="font-display text-4xl leading-[0.98] text-paper md:text-5xl">
              {SCENES[4].headline}
            </h2>
            <Link
              href="/analyze"
              className="group pointer-events-auto mt-8 inline-flex items-center gap-3 rounded-full bg-gradient-to-r from-amber to-cyan px-6 py-3.5 text-sm font-medium text-obsidian shadow-[0_0_44px_rgba(231,184,121,0.35)] transition hover:brightness-110"
            >
              Analyze My Resume →
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
