import { useEffect, useState } from 'react';
import { getNotifications } from '../api/notifications';
import type { AppNotification } from '../types/notification';

type ListState =
  | { status: 'loading' }
  | { status: 'success'; items: AppNotification[] }
  | { status: 'error' };

interface Options {
  enabled?: boolean;
  revision: number;
  limit: number;
  unreadOnly?: boolean;
}

export default function useNotifications({ enabled = true, revision, limit, unreadOnly = false }: Options) {
  const queryKey = `${limit}:${unreadOnly}`;
  const [result, setResult] = useState<{ key: string; state: ListState }>({ key: queryKey, state: { status: 'loading' } });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!enabled) return;
    let active = true;
    let controller: AbortController;
    let timeout: ReturnType<typeof setTimeout> | undefined;
    let nextRefresh: ReturnType<typeof setTimeout> | undefined;

    async function refresh() {
      controller = new AbortController();
      timeout = setTimeout(() => controller.abort(), 5000);
      try {
        const items = await getNotifications({ limit, unreadOnly }, controller.signal);
        if (active) setResult({ key: queryKey, state: { status: 'success', items } });
      } catch {
        if (active) setResult({ key: queryKey, state: { status: 'error' } });
      } finally {
        clearTimeout(timeout);
        if (active) nextRefresh = setTimeout(refresh, 30000);
      }
    }

    void refresh();
    return () => {
      active = false;
      clearTimeout(timeout);
      clearTimeout(nextRefresh);
      controller.abort();
    };
  }, [enabled, revision, limit, unreadOnly, queryKey, attempt]);

  function reload() {
    setResult({ key: queryKey, state: { status: 'loading' } });
    setAttempt((previous) => previous + 1);
  }

  // Never display results from the previous filter while the new query loads.
  const state: ListState = result.key === queryKey ? result.state : { status: 'loading' };
  return { state, reload };
}
