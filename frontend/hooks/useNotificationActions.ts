import { useEffect, useRef, useState } from 'react';
import { markAllNotificationsRead, markNotificationRead } from '../api/notifications';

export type NotificationActions = ReturnType<typeof useNotificationActions>;

export default function useNotificationActions(onChanged: () => void) {
  const [pendingId, setPendingId] = useState<number | 'all' | null>(null);
  const [feedback, setFeedback] = useState<{ error: boolean; message: string } | null>(null);
  const request = useRef<AbortController | null>(null);
  const mounted = useRef(false);

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; request.current?.abort(); };
  }, []);

  async function perform(id: number | 'all') {
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setPendingId(id);
    setFeedback(null);
    const timeout = setTimeout(() => controller.abort(), 10000);
    try {
      let message: string;
      if (id === 'all') {
        const count = await markAllNotificationsRead(controller.signal);
        message = count === 0 ? 'No unread notifications remained.'
          : `${count} ${count === 1 ? 'notification' : 'notifications'} marked as read.`;
      } else {
        const result = await markNotificationRead(id, controller.signal);
        message = result === 'read' ? 'Notification marked as read.'
          : 'Notification was already read or is no longer available.';
      }
      if (mounted.current) setFeedback({ error: false, message });
    } catch {
      if (mounted.current) setFeedback({ error: true, message: 'Could not confirm the change. Refreshing the list; please check its status before trying again.' });
    } finally {
      clearTimeout(timeout);
      request.current = null;
      // A lost response may follow a committed write: always re-read server state.
      if (mounted.current) {
        onChanged();
        setPendingId(null);
      }
    }
  }

  return { pendingId, feedback, markRead: (id: number) => perform(id), markAllRead: () => perform('all') };
}
