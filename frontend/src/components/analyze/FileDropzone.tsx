'use client';

import { useRef, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { FileText, UploadCloud, X } from 'lucide-react';
import { validatePdfMagic, validateResumeFile } from '@/lib/api';

interface Props {
  file: File | null;
  onChange: (file: File | null) => void;
  error: string | null;
  onError: (message: string | null) => void;
}

function formatSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function FileDropzone({ file, onChange, error, onError }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [checking, setChecking] = useState(false);

  const accept = async (candidate: File | undefined) => {
    if (!candidate) return;
    const basicError = validateResumeFile(candidate);
    if (basicError) {
      onError(basicError);
      return;
    }
    setChecking(true);
    const magicError = await validatePdfMagic(candidate);
    setChecking(false);
    if (magicError) {
      onError(magicError);
      return;
    }
    onError(null);
    onChange(candidate);
  };

  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <label className="font-mono text-[10px] uppercase tracking-[0.24em] text-amber">
          01 / Resume · PDF only
        </label>
        <span className="font-mono text-[10px] text-muted/70">Max 5 MB</span>
      </div>

      <motion.div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={(e) => {
          e.preventDefault();
          setDragging(false);
        }}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          void accept(e.dataTransfer.files[0]);
        }}
        animate={{
          boxShadow: dragging
            ? '0 0 0 1px rgba(126,227,224,0.65), 0 0 55px rgba(126,227,224,0.22), inset 0 0 40px rgba(126,227,224,0.08)'
            : '0 0 0 1px rgba(234,228,216,0.09)',
          borderColor: dragging ? 'rgba(126,227,224,0.7)' : 'rgba(234,228,216,0.1)',
        }}
        transition={{ duration: 0.25 }}
        className="relative flex min-h-[210px] cursor-pointer flex-col items-center justify-center overflow-hidden rounded-lg bg-[#0d1017] p-6 text-center"
        onClick={() => inputRef.current?.click()}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') inputRef.current?.click();
        }}
        aria-label="Upload a PDF resume"
      >
        <AnimatePresence mode="wait">
          {file ? (
            <motion.div
              key="selected"
              initial={{ opacity: 0, scale: 0.96 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0 }}
              className="flex flex-col items-center gap-3"
            >
              <div className="flex h-12 w-12 items-center justify-center rounded-full border border-amber/40 bg-amber/10 text-amber">
                <FileText className="h-5 w-5" />
              </div>
              <div>
                <p className="max-w-[260px] truncate text-sm font-medium text-paper">{file.name}</p>
                <p className="mt-1 font-mono text-[10px] uppercase tracking-[0.18em] text-muted">
                  PDF · {formatSize(file.size)} · ready to scan
                </p>
              </div>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  onChange(null);
                  if (inputRef.current) inputRef.current.value = '';
                }}
                className="mt-1 inline-flex items-center gap-1.5 rounded-full border border-white/15 px-3 py-1 font-mono text-[10px] uppercase tracking-wider text-muted transition hover:border-white/40 hover:text-paper"
              >
                <X className="h-3 w-3" /> Remove
              </button>
            </motion.div>
          ) : (
            <motion.div
              key="empty"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="flex flex-col items-center"
            >
              <motion.div
                animate={{ y: dragging ? -4 : [0, -5, 0] }}
                transition={{ duration: dragging ? 0.2 : 3, repeat: dragging ? 0 : Infinity }}
                className={`mb-4 flex h-14 w-14 items-center justify-center rounded-full border transition ${
                  dragging
                    ? 'border-cyan bg-cyan/10 text-cyan shadow-glow'
                    : 'border-white/15 bg-white/[0.03] text-amber'
                }`}
              >
                <UploadCloud className="h-6 w-6" />
              </motion.div>
              <p className="text-sm text-paper">
                {checking ? 'Verifying PDF…' : 'Drop your resume here'}
              </p>
              <p className="mt-1.5 text-xs text-muted">
                or <span className="text-amber underline underline-offset-4">browse files</span>
              </p>
              <p className="mt-4 font-mono text-[9px] uppercase tracking-[0.22em] text-muted/60">
                Text-based PDF · scanned images cannot be parsed
              </p>
            </motion.div>
          )}
        </AnimatePresence>
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf,.pdf"
          className="hidden"
          onChange={(e) => void accept(e.target.files?.[0])}
        />
      </motion.div>

      {error && (
        <p role="alert" className="mt-2.5 font-mono text-[11px] text-red-300">
          {error}
        </p>
      )}
    </div>
  );
}
