"use client";
import { useCallback, useEffect, useRef, useState } from "react";

/** Poll an async fetcher. Keeps last good data on error and exposes the error. */
export function usePoll<T>(fetcher: () => Promise<T>, ms: number, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  // Hold the latest fetcher in a ref so callers can pass inline closures without restarting the interval each render.
  const ref = useRef(fetcher);
  ref.current = fetcher;
  const run = useCallback(async () => {
    try { setData(await ref.current()); setError(null); } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
  }, []);
  useEffect(() => {
    void run();
    if (ms <= 0) return;
    const t = setInterval(run, ms);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ms, run, ...deps]);
  return { data, error, refresh: run };
}
