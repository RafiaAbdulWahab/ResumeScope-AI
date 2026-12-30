'use client';

interface Props {
  value: string;
  onChange: (value: string) => void;
  error: string | null;
}

export function JobDescriptionBox({ value, onChange, error }: Props) {
  return (
    <div className="flex h-full flex-col">
      <div className="mb-3 flex items-center justify-between">
        <label
          htmlFor="job-description"
          className="font-mono text-[10px] uppercase tracking-[0.24em] text-amber"
        >
          02 / Target job description
        </label>
        <span className="font-mono text-[10px] text-muted/70">{value.length} chars</span>
      </div>
      <textarea
        id="job-description"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="Paste the full job posting here — responsibilities, required skills, and qualifications. We extract real keywords from this text to measure your match."
        className="min-h-[210px] w-full flex-1 resize-y rounded-lg border border-white/10 bg-[#0d1017] p-5 text-sm leading-relaxed text-paper placeholder:text-muted/45 focus:border-amber/50 focus:outline-none focus:ring-1 focus:ring-amber/25"
      />
      {error && (
        <p role="alert" className="mt-2.5 font-mono text-[11px] text-red-300">
          {error}
        </p>
      )}
    </div>
  );
}
