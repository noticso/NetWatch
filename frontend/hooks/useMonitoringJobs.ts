import { useEffect } from 'react';
import { getMonitoringJobs } from '../api/scheduler';
import useAsync from './useAsync';
import useDashboardNotifications from './useDashboardNotifications';
import useDebouncedCallback from './useDebouncedCallback';
import useReconnectSync from './useReconnectSync';

/** REST re-read period that keeps last/next run times current (the scheduler has no WebSocket event). */
export const JOBS_REFRESH_MS = 30000;

/**
 * Scheduler jobs; the backend is the only source of truth. Re-read after a
 * monitored host's ICMP run, periodically, and after reconnection.
 */
export default function useMonitoringJobs() {
  const { live } = useDashboardNotifications();
  const jobs = useAsync(getMonitoringJobs, 'monitoring-jobs');
  const { state, refresh } = jobs;
  const scheduleRefresh = useDebouncedCallback(refresh, 1000);

  useEffect(() => live.subscribe((event) => {
    if (event.event !== 'ICMP_UPDATE' || state.status !== 'success') return;
    if (state.data.some((job) => job.host_id === event.data.host_id)) scheduleRefresh();
  }), [live, state, scheduleRefresh]);

  useEffect(() => {
    const timer = setInterval(refresh, JOBS_REFRESH_MS);
    return () => clearInterval(timer);
  }, [refresh]);

  useReconnectSync(live.connection, refresh);
  return jobs;
}
