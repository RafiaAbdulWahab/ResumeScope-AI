/**
 * Shared landing-page constants, scene data and scroll/frame mapping helpers.
 * The landing experience scrubs a 96 frame canvas between frame 0 and frame 95
 * while the page scrolls through ~500vh.
 */

export const FRAME_COUNT = 96;
export const SCENE_COUNT = 5;

/** Scroll-progress boundaries (0..1) where the story scenes switch. */
export const SCENE_BOUNDARIES: number[] = [0.18, 0.48, 0.72, 0.88];

export interface LandingScene {
  id: number;
  key: string;
  label: string;
  kicker: string;
  headline?: string;
  cue?: string;
  pill?: string;
  keywords?: string[];
  rewriteWeak?: string;
  rewriteStrong?: string;
  scoreStart?: number;
  scoreEnd?: number;
}

export const SCENES: LandingScene[] = [
  {
    id: 0,
    key: 'signal',
    label: 'Signal',
    kicker: '01 / RESUMESCOPE AI',
    headline: 'Every resume has a signal.',
    cue: 'Scroll to scan ↓',
  },
  {
    id: 1,
    key: 'scan',
    label: 'Live Scan',
    kicker: '02 / LIVE AI SCAN',
    headline: 'Read line by line. Zero guesswork.',
    pill: 'PARSING SECTIONS · RAG INDEXING',
  },
  {
    id: 2,
    key: 'network',
    label: 'Neural Network',
    kicker: '03 / NEURAL NETWORK',
    keywords: ['TypeScript ✓', 'System Design ✓', 'Redis Locks +'],
    scoreStart: 62,
    scoreEnd: 94,
  },
  {
    id: 3,
    key: 'rewrite',
    label: 'Rewrite',
    kicker: '04 / REWRITE',
    rewriteWeak:
      'Led migration of checkout services to TypeScript, cutting latency 34%.',
    rewriteStrong:
      '"Reduced p95 latency by 34% across 12 high-traffic endpoints."',
  },
  {
    id: 4,
    key: 'begin',
    label: 'Begin',
    kicker: '05 / YOUR TURN',
    headline: 'Make every line count.',
  },
];

export function clamp01(value: number): number {
  if (!Number.isFinite(value)) return 0;
  return Math.min(1, Math.max(0, value));
}

export function clamp(value: number, min: number, max: number): number {
  if (!Number.isFinite(value)) return min;
  return Math.min(max, Math.max(min, value));
}

export function easeInOutCubic(t: number): number {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

/** Frame index (0..95) for a scroll progress (0..1). */
export function frameIndexAtProgress(progress: number): number {
  const t = clamp01(progress);
  return Math.min(FRAME_COUNT - 1, Math.floor(t * FRAME_COUNT));
}

/** Scene index (0..4) for a scroll progress (0..1). */
export function sceneIndexAtProgress(progress: number): number {
  const t = clamp01(progress);
  if (t < SCENE_BOUNDARIES[0]) return 0;
  if (t < SCENE_BOUNDARIES[1]) return 1;
  if (t < SCENE_BOUNDARIES[2]) return 2;
  if (t < SCENE_BOUNDARIES[3]) return 3;
  return SCENE_COUNT - 1;
}

/** Normalized 0..1 progress of the given scene, based on scroll progress. */
export function sceneProgressAt(progress: number, scene: number): number {
  const boundaries = [0, ...SCENE_BOUNDARIES, 1];
  const start = boundaries[scene] ?? 0;
  const end = boundaries[scene + 1] ?? 1;
  return clamp01((clamp01(progress) - start) / (end - start));
}
