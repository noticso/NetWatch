import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { connectLive, getLiveUrl } from '../api/liveConnection';
import type { LiveStatus } from '../api/liveConnection';
import { parseLiveEvent, type LiveEvent } from '../api/liveEvents';

export type LiveListener = (event: LiveEvent) => void;

export interface LiveChannel {
  status: LiveStatus;
  /**
   * Increments each time the socket connects after an outage (a dropped
   * connection or a failed first attempt), so pages re-read REST data that
   * changed meanwhile. A clean first connection does not increment it.
   */
  connection: number;
  subscribe: (listener: LiveListener) => () => void;
}

// The single WebSocket is owned by the layout; pages subscribe instead of opening their own.
export default function useLiveConnection() {
  const [status, setStatus] = useState<LiveStatus>('connecting');
  const [connection, setConnection] = useState(0);
  const [notificationRevision, setNotificationRevision] = useState(0);
  const listeners = useRef(new Set<LiveListener>());
  const hadOutage = useRef(false);
  const refreshNotifications = useCallback(() => setNotificationRevision((revision) => revision + 1), []);
  const subscribe = useCallback((listener: LiveListener) => {
    listeners.current.add(listener);
    return () => { listeners.current.delete(listener); };
  }, []);

  useEffect(() => {
    return connectLive(getLiveUrl(window.location.origin), (nextStatus) => {
      setStatus(nextStatus);
      if (nextStatus === 'reconnecting') hadOutage.current = true;
      if (nextStatus === 'connected') {
        refreshNotifications();
        if (hadOutage.current) setConnection((previous) => previous + 1);
        hadOutage.current = false;
      }
    }, refreshNotifications, (raw) => {
      const event = parseLiveEvent(raw);
      if (event) for (const listener of listeners.current) listener(event);
    });
  }, [refreshNotifications]);

  // Stable identity: subscribers re-subscribe only when the channel really changes.
  const live = useMemo<LiveChannel>(() => ({ status, connection, subscribe }), [status, connection, subscribe]);
  return { status, notificationRevision, refreshNotifications, live };
}
