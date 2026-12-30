'use client';

import { useEffect } from 'react';
import { animate, motion, useMotionValue, useTransform } from 'framer-motion';
import { Subscores } from '@/lib/types';

const R = 74;
const C = 2 * Math.PI * R;

export function ScoreRing({ score, subscores }: { score: number; subscores: Subscores }) {
  const value = useMotionValue(0);
  const rounded = useTransform(value, (v) => String(Math.round(v)));
  const offset = useTransform(value, (v) => C * (1 - v / 100));

  useEffect(() => {
    const controls = animate(value, score, { duration: 1.4, ease: [0.16, 1, 0.3, 1] });
    return () => controls.stop();
  }, [score, value]);

  const bars: Array<[string, number]> = [
    ['Keyword match', subscores.keyword_match],
    ['Impact', subscores.impact],
    ['Structure', subscores.format],
    ['Clarity', subscores.clarity],
  ];

  return (
    <div className="panel flex flex-col gap-6 rounded-lg p-6 sm:flex-row sm:items-center">
      <div className="relative h-[176px] w-[176px] shrink-0">
        <svg viewBox="0 0 176 176" className="h-full w-full -rotate-90">
          <circle cx="88" cy="88" r={R} fill="none" stroke="rgba(234,228,216,0.1)" strokeWidth="7" />
          <motion.circle
            cx="88"
            cy="88"
            r={R}
            fill="none"
            stroke="url(#atsGradient)"
            strokeWidth="7"
            strokeLinecap="round"
            strokeDasharray={C}
            style={{ strokeDashoffset: offset }}
          />
          <defs>
            <linearGradient id="atsGradient" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#e7b879" />
              <stop offset="100%" stopColor="#7ee3e0" />
            </linearGradient>
          </defs>
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <motion.span className="font-display text-5xl text-paper">{rounded}</motion.span>
          <span className="mt-1 font-mono text-[9px] uppercase tracking-[0.22em] text-muted">
            ATS Score
          </span>
        </div>
      </div>

      <div className="flex-1 space-y-3.5">
        <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-amber">
          Score breakdown
        </p>
        {bars.map(([label, val]) => (
          <div key={label}>
            <div className="flex justify-between font-mono text-[11px]">
              <span className="text-muted">{label}</span>
              <span className="text-paper">{val}</span>
            </div>
            <div className="mt-1.5 h-[3px] overflow-hidden rounded-full bg-white/10">
              <motion.div
                className="h-full bg-gradient-to-r from-amber to-cyan"
                initial={{ width: 0 }}
                animate={{ width: `${val}%` }}
                transition={{ duration: 1.1, ease: 'easeOut' }}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
