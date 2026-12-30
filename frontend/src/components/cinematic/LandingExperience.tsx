'use client';

import { useEffect, useRef, useState } from 'react';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { FRAME_COUNT, frameIndexAtProgress, sceneIndexAtProgress } from '@/lib/landing';
import { usePrefersReducedMotion } from '@/lib/motion';
import { FrameCanvas } from './FrameCanvas';
import { SceneOverlays } from './SceneOverlays';
import { ProgressHUD } from './ProgressHUD';
import { TopNav } from './TopNav';
import { ReducedMotionScenes } from './ReducedMotionScenes';

export function LandingExperience() {
  const reduced = usePrefersReducedMotion();
  const [progress, setProgress] = useState(0);
  const [activeScene, setActiveScene] = useState(0);
  const [preloadDone, setPreloadDone] = useState(0);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  // Scroll scrub: pinned sticky viewport over a ~500vh scroll area.
  // ScrollTrigger (scrub: 0.6) drives the frame index and the scene overlays.
  useEffect(() => {
    if (reduced) return;
    gsap.registerPlugin(ScrollTrigger);
    const el = scrollRef.current;
    if (!el) return;

    let trigger: ScrollTrigger | null = null;

    const update = () => {
      if (!trigger) return;
      const p = trigger.progress;
      setProgress(p);
      setActiveScene(sceneIndexAtProgress(p));
    };

    trigger = ScrollTrigger.create({
      trigger: el,
      start: 'top top',
      end: 'bottom bottom',
      scrub: 0.6,
      onUpdate: update,
    });
    update();

    return () => {
      if (trigger) {
        trigger.kill();
      }
    };
  }, [reduced]);

  if (reduced) {
    return <ReducedMotionScenes />;
  }

  // Frame index scrubbed from scroll progress (frame 0 = frame_0001).
  const frameIndex = frameIndexAtProgress(progress);

  return (
    <main className="relative min-h-screen bg-obsidian text-paper">
      {/* Minimal top navbar + top progress indicator (01–05) */}
      <TopNav />
      <ProgressHUD active={activeScene} progress={progress} />

      {/* Preload progress (only visible while frames load) */}
      {preloadDone < FRAME_COUNT && (
        <div className="pointer-events-none fixed left-1/2 top-[72px] z-50 -translate-x-1/2">
          <div className="h-px w-40 overflow-hidden rounded-full bg-white/10">
            <div
              className="h-full bg-gradient-to-r from-amber to-cyan"
              style={{ width: `${Math.round((preloadDone / FRAME_COUNT) * 100)}%` }}
            />
          </div>
          <span className="mt-2 block text-center font-mono text-[9px] uppercase tracking-[0.24em] text-muted">
            Frames {preloadDone}/{FRAME_COUNT}
          </span>
        </div>
      )}

      {/* Scroll stage: ~500vh total, sticky full-viewport frame layer */}
      <div ref={scrollRef} className="relative min-h-[500vh]">
        <div className="sticky top-0 h-[100svh] w-full">
          {/* Canvas layer: #060608 with subtle vignette + film grain */}
          <div className="absolute inset-0 bg-[#060608]" />
          <div className="absolute inset-0 z-10 pointer-events-none vignette-subtle" />
          <div className="absolute inset-0 z-10 pointer-events-none film-grain" />
          <div className="spotlight absolute inset-0" />
          <FrameCanvas frameIndex={frameIndex} onPreloadProgress={setPreloadDone} />
          {/* Cinematic story overlays (never cover the center glass slab) */}
          <SceneOverlays progress={progress} />
        </div>
      </div>
    </main>
  );
}
