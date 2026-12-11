import { useEffect, useRef, useState } from 'react';
import { markNotificationRead } from '../api/notifications';

export default function useMarkNotificationRead(onChanged: () => void) {
  const [pendingId, setPendingId] = useState<number | null>(null);
  const [feedback, setFeedback] = useState<{ error: boolean; message: string } | null>(null);
  const request = useRef<AbortController | null>(null);
  const mounted = useRef(false);

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; request.current?.abort(); };
  }, []);

  async function markRead(id: number) {
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setPendingId(id);
    setFeedback(null);
    const timeout = setTimeout(() => controller.abort(), 10000);
    try {
      const result = await markNotificationRead(id, controller.signal);
      if (mounted.current) setFeedback({ error: false, message: result === 'read'
        ? 'Notification marked as read.' : 'Notification was already read or is no longer available.' });
    } catch {
      if (mounted.current) setFeedback({ error: true, message: 'Could not confirm the change. Refreshing the list; please check its status before trying again.' });
    } finally {
      clearTimeout(timeout);
      request.current = null;
      // Even a lost response may follow a committed write: re-read server state.
      onChanged();
      if (mounted.current) setPendingId(null);
    }
  }

  return { pendingId, feedback, markRead };
}
