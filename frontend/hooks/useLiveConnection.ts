import { useCallback, useEffect, useRef, useState } from 'react';
import { connectLive, getLiveUrl } from '../api/liveConnection';
import type { LiveStatus } from '../api/liveConnection';
import { parseLiveEvent, type LiveEvent } from '../api/liveEvents';

export type LiveListener = (event: LiveEvent) => void;

export interface LiveChannel {
  status: LiveStatus;
  /** Increments on every (re)connection so pages can re-read REST data missed while offline. */
  connection: number;
  subscribe: (listener: LiveListener) => () => void;
}

// The single WebSocket is owned by the layout; pages subscribe instead of opening their own.
export default function useLiveConnection() {
  const [status, setStatus] = useState<LiveStatus>('connecting');
  const [connection, setConnection] = useState(0);
  const [notificationRevision, setNotificationRevision] = useState(0);
  const listeners = useRef(new Set<LiveListener>());
  const refreshNotifications = useCallback(() => setNotificationRevision((revision) => revision + 1), []);
  const subscribe = useCallback((listener: LiveListener) => {
    listeners.current.add(listener);
    return () => { listeners.current.delete(listener); };
  }, []);

  useEffect(() => {
    return connectLive(getLiveUrl(window.location.origin), (nextStatus) => {
      setStatus(nextStatus);
      if (nextStatus === 'connected') {
        refreshNotifications();
        setConnection((previous) => previous + 1);
      }
    }, refreshNotifications, (raw) => {
      const event = parseLiveEvent(raw);
      if (event) for (const listener of listeners.current) listener(event);
    });
  }, [refreshNotifications]);

  const live: LiveChannel = { status, connection, subscribe };
  return { status, notificationRevision, refreshNotifications, live };
}
