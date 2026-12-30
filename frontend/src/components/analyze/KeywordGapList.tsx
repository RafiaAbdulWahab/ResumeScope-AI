'use client';

import { motion } from 'framer-motion';
import { Check, Plus } from 'lucide-react';
import { KeywordGap } from '@/lib/types';

export function KeywordGapList({
  gaps,
  matched,
}: {
  gaps: KeywordGap[];
  matched: string[];
}) {
  return (
    <div className="panel rounded-lg p-6">
      <div className="flex items-center justify-between">
        <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-amber">
          Keyword gap
        </p>
        <span className="font-mono text-[10px] text-muted">
          {matched.length} matched · {gaps.length} missing
        </span>
      </div>

      {gaps.length > 0 && (
        <div className="mt-4">
          <p className="mb-2.5 font-mono text-[10px] uppercase tracking-[0.16em] text-muted">
            Missing from your resume
          </p>
          <div className="flex flex-wrap gap-2">
            {gaps.map((gap, i) => (
              <motion.span
                key={`${gap.keyword}-${i}`}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: Math.min(i * 0.05, 0.5) }}
                className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 font-mono text-[11px] ${
                  gap.importance === 'high'
                    ? 'border-amber/50 bg-amber/10 text-amber'
                    : gap.importance === 'medium'
                      ? 'border-cyan/35 bg-cyan/[0.06] text-cyan'
                      : 'border-white/15 bg-white/[0.03] text-paper/75'
                }`}
                title={`${gap.category} · ${gap.importance} priority`}
              >
                <Plus className="h-3 w-3" />
                {gap.keyword}
                <span className="text-[9px] uppercase opacity-60">{gap.importance}</span>
              </motion.span>
            ))}
          </div>
        </div>
      )}

      {matched.length > 0 && (
        <div className="mt-5 border-t border-white/10 pt-4">
          <p className="mb-2.5 font-mono text-[10px] uppercase tracking-[0.16em] text-muted">
            Already present
          </p>
          <div className="flex flex-wrap gap-2">
            {matched.slice(0, 18).map((kw) => (
              <span
                key={kw}
                className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-2.5 py-1 font-mono text-[10px] text-muted"
              >
                <Check className="h-3 w-3 text-cyan/70" />
                {kw}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
