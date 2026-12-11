import { useEffect } from 'react';
import type { LiveEvent } from '../api/liveEvents';
import useDashboardNotifications from './useDashboardNotifications';
import useDebouncedCallback from './useDebouncedCallback';
import useReconnectSync from './useReconnectSync';

/** Re-reads REST data when a matching live event arrives (coalesced) and after reconnection. */
export default function useLiveRefresh(refresh: () => void, matches: (event: LiveEvent) => boolean, delay = 500) {
  const { live } = useDashboardNotifications();
  const schedule = useDebouncedCallback(refresh, delay);
  useEffect(() => live.subscribe((event) => { if (matches(event)) schedule(); }), [live, matches, schedule]);
  useReconnectSync(live.connection, refresh);
}
