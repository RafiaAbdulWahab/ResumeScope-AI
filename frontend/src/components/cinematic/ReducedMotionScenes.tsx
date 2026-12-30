'use client';

import Link from 'next/link';
import { SCENES } from '@/lib/landing';
import { TopNav } from './TopNav';

/**
 * Static (prefers-reduced-motion) landing: render frame_0048.jpg with the
 * same clean copy as the scroll-scrubbed experience. All copy stays
 * reachable via normal page scrolling (no clipping container).
 */
export function ReducedMotionScenes() {
  return (
    <main className="min-h-screen bg-obsidian text-paper">
      <TopNav />
      {/* Static frame, full viewport */}
      <div className="relative h-screen w-full">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src="/frames/frame_0048.jpg"
          alt="Static frame from the cinematic sequence"
          className="h-full w-full object-cover"
        />
      </div>
      {/* Same clean copy, stacked and scrollable */}
      <div className="pointer-events-none">
        {SCENES.map((s, i) => (
          <section
            key={s.id}
            className="flex min-h-[60vh] flex-col justify-center px-6"
            aria-label={s.kicker}
          >
            <p className="mb-4 font-mono text-[10px] uppercase tracking-[0.3em] text-amber">
              {s.kicker}
            </p>
            {s.headline ? (
              <h2 className="max-w-[380px] font-display text-4xl leading-[0.98] text-paper md:text-5xl">
                {s.headline}
              </h2>
            ) : null}
            {s.cue ? (
              <p className="mt-8 font-mono text-[10px] uppercase tracking-[0.24em] text-paper/60">
                {s.cue}
              </p>
            ) : null}
            {s.pill ? (
              <p className="panel mt-6 inline-flex rounded-full px-4 py-2 font-mono text-[10px] uppercase tracking-[0.18em] text-cyan">
                {s.pill}
              </p>
            ) : null}
            {s.keywords ? (
              <div className="panel mt-6 flex flex-wrap gap-2 p-4">
                {s.keywords.map((k) => (
                  <span
                    key={k}
                    className="rounded-full border border-white/15 bg-white/5 px-2.5 py-1 font-mono text-[10px] text-paper/85"
                  >
                    {k}
                  </span>
                ))}
              </div>
            ) : null}
            {s.scoreStart !== undefined || s.scoreEnd !== undefined ? (
              <div className="panel mt-6 flex items-center gap-4 p-4">
                <span className="font-mono text-[9px] uppercase tracking-[0.24em] text-muted">
                  ATS Score
                </span>
                <span className="font-display text-2xl text-paper">
                  {s.scoreEnd ?? s.scoreStart}
                </span>
              </div>
            ) : null}
            {s.rewriteStrong ? (
              <p className="panel mt-6 max-w-[440px] p-5 text-sm leading-relaxed text-paper">
                {s.rewriteStrong}
              </p>
            ) : null}
            {i === SCENES.length - 1 ? (
              <Link
                href="/analyze"
                className="group pointer-events-auto mt-8 inline-flex items-center gap-3 rounded-full bg-gradient-to-r from-amber to-cyan px-6 py-3.5 text-sm font-medium text-obsidian shadow-[0_0_44px_rgba(231,184,121,0.35)] transition hover:brightness-110"
              >
                Analyze My Resume →
              </Link>
            ) : null}
          </section>
        ))}
      </div>
    </main>
  );
}
