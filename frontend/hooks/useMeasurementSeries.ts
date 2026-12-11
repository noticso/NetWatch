import { useEffect } from 'react';
import { getICMPHistory } from '../api/history';
import { appendMeasurement, toMeasurement } from '../utils/liveUpdates';
import useAsync from './useAsync';
import useDashboardNotifications from './useDashboardNotifications';
import useReconnectSync from './useReconnectSync';

export const SERIES_CAP = 100;

/** Chronological ICMP series for one host: stored history plus live points, bounded in memory. */
export default function useMeasurementSeries(hostId: number | null) {
  const { live } = useDashboardNotifications();
  const { state, reload, refresh, mutate } = useAsync(
    async (signal) => (hostId === null ? [] : (await getICMPHistory(hostId, SERIES_CAP, signal)).reverse()),
    `series:${hostId}`,
  );

  useEffect(() => live.subscribe((event) => {
    if (event.event === 'ICMP_UPDATE' && event.data.host_id === hostId) {
      mutate((series) => appendMeasurement(series, toMeasurement(event.data), SERIES_CAP));
    }
  }), [live, hostId, mutate]);

  useReconnectSync(live.connection, refresh);
  return { state, reload };
}
