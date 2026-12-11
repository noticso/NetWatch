import { useCallback, useEffect, useRef } from 'react';
import { getHostOverviews, mergeHostStatus } from '../api/hostOverview';
import { getHosts } from '../api/hosts';
import { applyICMPUpdate } from '../utils/liveUpdates';
import useAsync from './useAsync';
import useDashboardNotifications from './useDashboardNotifications';
import useDebouncedCallback from './useDebouncedCallback';
import useReconnectSync from './useReconnectSync';

/**
 * Host rows kept current by WebSocket events. Live figures are patched in
 * place; status changes re-read only GET /hosts (one request). A full reload
 * (with per-host measurements) happens only for new hosts or after reconnection.
 */
export default function useHostOverviews() {
  const { live } = useDashboardNotifications();
  const { state, reload, refresh, mutate } = useAsync(getHostOverviews, 'host-overviews', 30000);
  const statusController = useRef<AbortController | null>(null);

  const refreshStatus = useCallback(() => {
    statusController.current?.abort();
    const controller = new AbortController();
    statusController.current = controller;
    getHosts(controller.signal).then((hosts) => {
      let needsFullReload = false;
      mutate((items) => mergeHostStatus(items, hosts) ?? (needsFullReload = true, items));
      if (needsFullReload) refresh();
    }).catch(() => { /* keep current rows; the next event or reconnection retries */ });
  }, [mutate, refresh]);
  useEffect(() => () => statusController.current?.abort(), []);

  const scheduleStatus = useDebouncedCallback(refreshStatus, 500);

  useEffect(() => live.subscribe((event) => {
    if (event.event === 'ICMP_UPDATE') {
      let unknownHost = false;
      mutate((items) => applyICMPUpdate(items, event.data) ?? (unknownHost = true, items));
      if (unknownHost) { refresh(); return; }
    }
    scheduleStatus();
  }), [live, mutate, refresh, scheduleStatus]);

  useReconnectSync(live.connection, refresh);
  return { state, reload, refresh };
}
