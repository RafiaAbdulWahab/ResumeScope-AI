'use client';

import {
  AnalysisResult,
  MAX_FILE_BYTES,
  StreamStatus,
  StreamSuggestionToken,
} from './types';

export class ApiError extends Error {
  status: number;
  constructor(message: string, status = 0) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

export function validateResumeFile(file: File): string | null {
  const nameOk = /\.pdf$/i.test(file.name);
  const typeOk =
    !file.type ||
    file.type === 'application/pdf' ||
    file.type === 'application/x-pdf';
  if (!nameOk || !typeOk) return 'PDF files only. Please choose a .pdf resume.';
  if (file.size === 0) return 'This file is empty. Please choose another PDF.';
  if (file.size > MAX_FILE_BYTES) return 'File is too large. Maximum size is 5 MB.';
  return null;
}

export async function validatePdfMagic(file: File): Promise<string | null> {
  const header = new Uint8Array(await file.slice(0, 5).arrayBuffer());
  const magic = String.fromCharCode(...header);
  if (magic !== '%PDF-') {
    return 'This file does not have a valid PDF header. Please upload a readable PDF.';
  }
  return null;
}

export interface StreamHandlers {
  onStatus?: (status: StreamStatus) => void;
  onResult?: (result: AnalysisResult) => void;
  onSuggestionToken?: (token: StreamSuggestionToken) => void;
  onDone?: (info: { analysis_id: string; total_suggestions: number }) => void;
  onError?: (message: string) => void;
}

async function readError(response: Response): Promise<string> {
  try {
    const body = await response.json();
    if (typeof body?.detail === 'string') return body.detail;
    if (Array.isArray(body?.detail)) {
      return body.detail.map((d: { msg?: string }) => d.msg || 'Validation error').join('; ');
    }
  } catch {
    // fall through
  }
  return `Request failed (${response.status}). Please try again.`;
}

export async function analyzeResumeStream(
  file: File,
  jobDescription: string,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const form = new FormData();
  form.append('file', file);
  form.append('job_description', jobDescription);

  let response: Response;
  try {
    response = await fetch('/api/analyze/stream', {
      method: 'POST',
      body: form,
      signal,
      headers: { Accept: 'text/event-stream' },
    });
  } catch (err) {
    if ((err as Error).name === 'AbortError') throw err;
    throw new ApiError('Cannot reach the analysis service. Check your connection.');
  }

  if (!response.ok) {
    throw new ApiError(await readError(response), response.status);
  }
  if (!response.body) {
    throw new ApiError('Streaming is not supported by this browser.');
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  const dispatch = (block: string) => {
    const lines = block.split('\n');
    let event = 'message';
    const dataLines: string[] = [];
    for (const line of lines) {
      if (line.startsWith('event:')) event = line.slice(6).trim();
      else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim());
    }
    if (dataLines.length === 0) return;
    const raw = dataLines.join('\n');
    let payload: Record<string, unknown>;
    try {
      payload = JSON.parse(raw);
    } catch {
      return;
    }
    switch (event) {
      case 'status':
        handlers.onStatus?.(payload as unknown as StreamStatus);
        break;
      case 'result':
        handlers.onResult?.(payload as unknown as AnalysisResult);
        break;
      case 'suggestion':
        handlers.onSuggestionToken?.(payload as unknown as StreamSuggestionToken);
        break;
      case 'done':
        handlers.onDone?.(payload as { analysis_id: string; total_suggestions: number });
        break;
      case 'error':
        handlers.onError?.(String(payload.detail || 'Analysis failed.'));
        break;
    }
  };

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let boundary = buffer.indexOf('\n\n');
      while (boundary !== -1) {
        const block = buffer.slice(0, boundary);
        buffer = buffer.slice(boundary + 2);
        if (block.trim()) dispatch(block);
        boundary = buffer.indexOf('\n\n');
      }
    }
    if (buffer.trim()) dispatch(buffer);
  } finally {
    reader.releaseLock();
  }
}

export async function exportImprovedResume(
  content: string,
  format: 'pdf' | 'docx',
  filename = 'ResumeScope-Improved',
): Promise<void> {
  const response = await fetch('/api/export', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ content, format, filename }),
  });
  if (!response.ok) throw new ApiError(await readError(response), response.status);

  const blob = await response.blob();
  const disposition = response.headers.get('Content-Disposition') || '';
  const match = disposition.match(/filename="?([^";]+)"?/i);
  const downloadName = match ? match[1] : `${filename}.${format}`;
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = downloadName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
