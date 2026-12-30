'use client';

import { useState } from 'react';
import { Download, FileText } from 'lucide-react';
import { exportImprovedResume } from '@/lib/api';

export function ExportControls({ content }: { content: string }) {
  const [busy, setBusy] = useState<'pdf' | 'docx' | null>(null);
  const [error, setError] = useState<string | null>(null);

  const download = async (format: 'pdf' | 'docx') => {
    setBusy(format);
    setError(null);
    try {
      await exportImprovedResume(content, format, 'ResumeScope-Improved');
    } catch (e) {
      setError((e as Error).message || 'Export failed.');
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="panel rounded-lg p-6">
      <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-amber">
        Export improved resume
      </p>
      <p className="mt-2 text-xs leading-relaxed text-muted">
        Download the rewritten resume text with your original roles and dates intact.
      </p>
      <div className="mt-4 flex flex-wrap gap-3">
        <button
          type="button"
          disabled={busy !== null}
          onClick={() => void download('pdf')}
          className="inline-flex items-center gap-2 rounded-full bg-paper px-5 py-2.5 text-xs font-medium text-obsidian transition hover:bg-amber disabled:opacity-50"
        >
          <Download className="h-3.5 w-3.5" />
          {busy === 'pdf' ? 'Preparing PDF…' : 'Download PDF'}
        </button>
        <button
          type="button"
          disabled={busy !== null}
          onClick={() => void download('docx')}
          className="inline-flex items-center gap-2 rounded-full border border-white/20 px-5 py-2.5 text-xs font-medium text-paper transition hover:border-amber/60 hover:text-amber disabled:opacity-50"
        >
          <FileText className="h-3.5 w-3.5" />
          {busy === 'docx' ? 'Preparing DOCX…' : 'Download DOCX'}
        </button>
      </div>
      {error && (
        <p role="alert" className="mt-3 font-mono text-[11px] text-red-300">
          {error}
        </p>
      )}
    </div>
  );
}
