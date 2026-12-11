import { useCallback, useEffect, useRef } from 'react';

/** Coalesces bursts of calls (e.g. several WebSocket events) into one. */
export default function useDebouncedCallback(callback: () => void, delay: number) {
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const latest = useRef(callback);
  useEffect(() => { latest.current = callback; });
  useEffect(() => () => clearTimeout(timer.current), []);
  return useCallback(() => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => latest.current(), delay);
  }, [delay]);
}
