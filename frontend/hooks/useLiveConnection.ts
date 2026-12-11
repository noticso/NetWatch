import { useCallback, useEffect, useState } from 'react';
import { connectLive, getLiveUrl } from '../api/liveConnection';
import type { LiveStatus } from '../api/liveConnection';

export default function useLiveConnection() {
  const [status, setStatus] = useState<LiveStatus>('connecting');
  const [notificationRevision, setNotificationRevision] = useState(0);
  const refreshNotifications = useCallback(() => setNotificationRevision((revision) => revision + 1), []);
  useEffect(() => {
    return connectLive(getLiveUrl(window.location.origin), (nextStatus) => {
      setStatus(nextStatus);
      // Re-read REST data after opening, including recovery from a missed event.
      if (nextStatus === 'connected') refreshNotifications();
    }, refreshNotifications);
  }, [refreshNotifications]);
  return { status, notificationRevision, refreshNotifications };
}
