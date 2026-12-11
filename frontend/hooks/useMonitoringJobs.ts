import { useEffect } from 'react';
import { getMonitoringJobs } from '../api/scheduler';
import useAsync from './useAsync';
import useDashboardNotifications from './useDashboardNotifications';
import useDebouncedCallback from './useDebouncedCallback';
import useReconnectSync from './useReconnectSync';

/** Scheduler jobs; re-read after a job's run is broadcast so next_run_time stays accurate. */
export default function useMonitoringJobs() {
  const { live } = useDashboardNotifications();
  const jobs = useAsync(getMonitoringJobs, 'monitoring-jobs');
  const { state, refresh } = jobs;
  const scheduleRefresh = useDebouncedCallback(refresh, 1000);

  useEffect(() => live.subscribe((event) => {
    if (event.event !== 'ICMP_UPDATE' || state.status !== 'success') return;
    const { hostname, ip_address } = event.data;
    if (state.data.some((job) => job.hostname === hostname || job.hostname === ip_address)) scheduleRefresh();
  }), [live, state, scheduleRefresh]);

  useReconnectSync(live.connection, refresh);
  return jobs;
}
