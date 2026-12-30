'use client';

import Link from 'next/link';
import { ArrowUpRight } from 'lucide-react';

export function TopNav() {
  return (
    <nav className="fixed inset-x-0 top-0 z-30 flex items-center justify-between border-b border-white/5 bg-[#060608]/80 px-6 py-4 backdrop-blur-md">
      <span className="font-mono text-[11px] uppercase tracking-[0.3em] text-amber">
        ResumeScope
      </span>
      <Link
        href="/analyze"
        className="group inline-flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.22em] text-paper/70 transition hover:text-amber"
      >
        Launch app
        <ArrowUpRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
      </Link>
    </nav>
  );
}
