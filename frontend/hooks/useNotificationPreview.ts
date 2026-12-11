import { useEffect, useState } from 'react';
import { getRecentNotifications } from '../api/notifications';
import type { AppNotification } from '../types/notification';

type PreviewState =
  | { status: 'loading' }
  | { status: 'success'; items: AppNotification[] }
  | { status: 'error' };

export default function useNotificationPreview(open: boolean, revision: number) {
  const [state, setState] = useState<PreviewState>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!open) return;
    let active = true;
    let controller: AbortController;
    let timeout: ReturnType<typeof setTimeout> | undefined;
    let nextRefresh: ReturnType<typeof setTimeout> | undefined;

    async function refresh() {
      controller = new AbortController();
      timeout = setTimeout(() => controller.abort(), 5000);
      try {
        const items = await getRecentNotifications(controller.signal);
        if (active) setState({ status: 'success', items });
      } catch {
        if (active) setState({ status: 'error' });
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
  }, [open, revision, attempt]);

  function reload() {
    setState({ status: 'loading' });
    setAttempt((previous) => previous + 1);
  }

  return { state, reload };
}
