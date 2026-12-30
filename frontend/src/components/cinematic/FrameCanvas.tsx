'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { FRAME_COUNT } from '@/lib/landing';

export const FRAME_NAMES: string[] = Array.from(
  { length: FRAME_COUNT },
  (_, i) => `/frames/frame_${String(i + 1).padStart(4, '0')}.jpg`,
);

interface FrameCanvasProps {
  frameIndex: number;
  onPreloadProgress?: (done: number) => void;
}

/**
 * Full-viewport frame canvas.
 * - Preloads all frames, then draws the current frame with object-cover
 *   aspect math (scale = max(cw/imgW, ch/imgH), centered).
 * - Honors window.devicePixelRatio and re-sizes on window resize.
 * - frameIndex 0 is frame_0001, drawn as soon as it is available.
 */
export function FrameCanvas({ frameIndex, onPreloadProgress }: FrameCanvasProps) {
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const imagesRef = useRef<Array<HTMLImageElement | null>>([]);
  const frameIndexRef = useRef(frameIndex);
  const [size, setSize] = useState<{ width: number; height: number }>({ width: 0, height: 0 });

  useEffect(() => {
    frameIndexRef.current = frameIndex;
  }, [frameIndex]);

  const draw = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const img = imagesRef.current[frameIndexRef.current];
    if (!img || !img.naturalWidth || !img.naturalHeight) return;
    // Backing store is in device pixels; cw/ch are device pixels too.
    const cw = canvas.width;
    const ch = canvas.height;
    const scale = Math.max(cw / img.naturalWidth, ch / img.naturalHeight);
    const dw = img.naturalWidth * scale;
    const dh = img.naturalHeight * scale;
    const dx = (cw - dw) / 2;
    const dy = (ch - dh) / 2;
    ctx.clearRect(0, 0, cw, ch);
    ctx.drawImage(img, dx, dy, dw, dh);
  }, []);

  // Draw whenever the frame index or the canvas size changes.
  useEffect(() => {
    draw();
  }, [frameIndex, size, draw]);

  // Preload all frames sequentially; report progress; draw the current
  // frame as soon as its image is available (frame 1 immediately).
  useEffect(() => {
    let cancelled = false;
    let done = 0;
    const loadNext = (i: number) => {
      if (i >= FRAME_COUNT) return;
      const img = new Image();
      const load = () => {
        if (cancelled) return;
        imagesRef.current[i] = img;
        done += 1;
        if (typeof onPreloadProgress === 'function') onPreloadProgress(done);
        // The current frame may now be drawable.
        draw();
        if (i + 1 < FRAME_COUNT) loadNext(i + 1);
      };
      img.onload = load;
      img.onerror = load;
      img.src = FRAME_NAMES[i];
    };
    loadNext(0);
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Resize handling: devicePixelRatio + window resize.
  useEffect(() => {
    const wrap = wrapRef.current;
    const canvas = canvasRef.current;
    if (!wrap || !canvas) return;

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const width = wrap.clientWidth;
      const height = wrap.clientHeight;
      if (width <= 0 || height <= 0) return;
      canvas.width = Math.max(1, Math.round(width * dpr));
      canvas.height = Math.max(1, Math.round(height * dpr));
      setSize((prev) => (prev.width === width && prev.height === height ? prev : { width, height }));
    };

    const observer = new ResizeObserver(resize);
    observer.observe(wrap);
    resize();

    const onWindowResize = () => resize();
    window.addEventListener('resize', onWindowResize);

    return () => {
      observer.disconnect();
      window.removeEventListener('resize', onWindowResize);
    };
  }, []);

  return (
    <div ref={wrapRef} className="absolute inset-0 z-0 h-full w-full">
      <canvas ref={canvasRef} className="h-full w-full" />
    </div>
  );
}
