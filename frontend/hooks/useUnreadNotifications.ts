import { useEffect, useState } from 'react';
import { getUnreadCount } from '../api/notifications';

export type UnreadState =
  | { status: 'loading' }
  | { status: 'success'; count: number }
  | { status: 'error' };

export default function useUnreadNotifications(revision: number): UnreadState {
  const [state, setState] = useState<UnreadState>({ status: 'loading' });

  useEffect(() => {
    let active = true;
    let controller: AbortController;
    let timeout: ReturnType<typeof setTimeout> | undefined;
    let nextRefresh: ReturnType<typeof setTimeout> | undefined;

    async function refresh() {
      controller = new AbortController();
      timeout = setTimeout(() => controller.abort(), 5000);
      try {
        const count = await getUnreadCount(controller.signal);
        if (active) setState({ status: 'success', count });
      } catch {
        if (active) setState({ status: 'error' });
      } finally {
        clearTimeout(timeout);
        // Read-status mutations currently have no WebSocket event.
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
  }, [revision]);

  return state;
}
