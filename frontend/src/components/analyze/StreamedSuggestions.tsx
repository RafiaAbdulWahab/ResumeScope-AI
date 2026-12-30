'use client';

import { motion } from 'framer-motion';
import { ShieldCheck, Sparkles } from 'lucide-react';
import { StreamSuggestionToken, Suggestion } from '@/lib/types';

interface Props {
  suggestions: Suggestion[];
  streaming: Suggestion[];
  activeToken?: StreamSuggestionToken | null;
  done: boolean;
}

export function StreamedSuggestions({ suggestions, streaming, activeToken, done }: Props) {
  const list = suggestions.length > 0 ? suggestions : streaming;

  return (
    <div className="panel rounded-lg p-6">
      <div className="flex items-center justify-between">
        <p className="flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.22em] text-amber">
          <Sparkles className="h-3.5 w-3.5" /> AI bullet rewrites
        </p>
        <span className="flex items-center gap-1.5 font-mono text-[10px] text-cyan">
          <ShieldCheck className="h-3.5 w-3.5" /> RAG-grounded
        </span>
      </div>

      {list.length === 0 && !activeToken ? (
        <p className="mt-5 text-sm text-muted">
          Rewrites will stream here word by word once your resume is scored.
        </p>
      ) : (
        <div className="mt-5 space-y-5">
          {list.map((item, i) => {
            const live = streaming[i];
            const typed = live?.rewritten ?? item.rewritten;
            const isCurrent = activeToken?.index === i && !done;
            return (
              <motion.article
                key={item.id || i}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                className="border-l border-amber/40 pl-4"
              >
                <div className="mb-2 flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.18em] text-muted">
                  <span>{item.section || 'Experience'}</span>
                  <span className="text-amber/80">#{String(i + 1).padStart(2, '0')}</span>
                </div>
                {item.original && (
                  <p className="text-xs leading-relaxed text-muted/60 line-through">
                    {item.original}
                  </p>
                )}
                <p className="mt-2 text-sm leading-relaxed text-paper">
                  {typed}
                  {isCurrent && (
                    <span className="ml-0.5 inline-block h-3.5 w-[2px] animate-pulse bg-cyan align-middle" />
                  )}
                </p>
                {item.rationale && (
                  <p className="mt-2 font-mono text-[10px] leading-relaxed text-muted/80">
                    Why: {item.rationale}
                  </p>
                )}
                {item.grounded_in?.length > 0 && (
                  <p className="mt-2 font-mono text-[10px] leading-relaxed text-cyan/70">
                    Evidence ·{' '}
                    {item.grounded_in
                      .slice(0, 2)
                      .map((e) => (e.length > 72 ? `${e.slice(0, 72)}…` : e))
                      .join(' · ')}
                  </p>
                )}
              </motion.article>
            );
          })}
        </div>
      )}
    </div>
  );
}
