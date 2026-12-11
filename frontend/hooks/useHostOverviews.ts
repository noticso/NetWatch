import { useEffect } from 'react';
import { getHostOverviews } from '../api/hostOverview';
import { applyICMPUpdate } from '../utils/liveUpdates';
import useAsync from './useAsync';
import useDashboardNotifications from './useDashboardNotifications';
import useDebouncedCallback from './useDebouncedCallback';
import useReconnectSync from './useReconnectSync';

/** Host rows kept current by WebSocket events; REST is re-read only when events can't be applied. */
export default function useHostOverviews() {
  const { live } = useDashboardNotifications();
  const { state, reload, refresh, mutate } = useAsync(getHostOverviews, 'host-overviews', 30000);
  const scheduleRefresh = useDebouncedCallback(refresh, 500);

  useEffect(() => live.subscribe((event) => {
    if (event.event === 'ALERT_UPDATE') { scheduleRefresh(); return; }
    let unknownHost = false;
    mutate((items) => applyICMPUpdate(items, event.data) ?? (unknownHost = true, items));
    if (unknownHost) scheduleRefresh();
  }), [live, mutate, scheduleRefresh]);

  useReconnectSync(live.connection, refresh);
  return { state, reload, refresh };
}
