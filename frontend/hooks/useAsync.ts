import { useCallback, useEffect, useState } from 'react';

export type AsyncState<T> =
  | { status: 'loading' }
  | { status: 'success'; data: T }
  | { status: 'error'; error: unknown };

/**
 * Runs an abortable loader when `key` changes; stale responses are discarded
 * and in-flight requests are cancelled on unmount.
 */
export default function useAsync<T>(load: (signal: AbortSignal) => Promise<T>, key: string, timeoutMs = 15000) {
  const [result, setResult] = useState<{ key: string; state: AsyncState<T> }>({ key, state: { status: 'loading' } });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    let active = true;
    load(controller.signal)
      .then((data) => { if (active) setResult({ key, state: { status: 'success', data } }); })
      .catch((error: unknown) => { if (active) setResult({ key, state: { status: 'error', error } }); })
      .finally(() => clearTimeout(timer));
    return () => { active = false; clearTimeout(timer); controller.abort(); };
    // `load` is intentionally keyed by `key` so inline closures don't refetch every render.
  }, [key, attempt, timeoutMs]);

  const reload = useCallback(() => {
    setResult({ key, state: { status: 'loading' } });
    setAttempt((previous) => previous + 1);
  }, [key]);

  const state: AsyncState<T> = result.key === key ? result.state : { status: 'loading' };
  return { state, reload };
}
