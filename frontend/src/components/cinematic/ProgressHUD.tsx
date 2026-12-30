'use client';

import { SCENES } from '@/lib/landing';

interface ProgressHUDProps {
  active: number;
  progress: number;
}

/** Minimal top progress indicator: scene numbers 01–05 synced to scroll. */
export function ProgressHUD({ active, progress }: ProgressHUDProps) {
  return (
    <div
      className="pointer-events-none fixed left-8 top-[72px] z-30 hidden md:block"
      aria-label="Scroll progress indicator"
    >
      <div className="flex items-center gap-3 font-mono text-[9px] uppercase tracking-[0.24em] text-muted">
        {SCENES.map((s, i) => (
          <span
            key={s.id}
            className={i === active ? 'text-paper' : 'text-muted/50 transition-opacity'}
            style={i === active ? { opacity: 1 } : { opacity: 0.45 }}
          >
            {String(i + 1).padStart(2, '0')}
          </span>
        ))}
      </div>
      <div className="mt-2 h-px w-24 overflow-hidden rounded-full bg-white/10">
        <div
          className="h-full bg-gradient-to-r from-amber to-cyan"
          style={{ width: `${Math.round(Math.min(1, Math.max(0, progress)) * 100)}%` }}
        />
      </div>
    </div>
  );
}
