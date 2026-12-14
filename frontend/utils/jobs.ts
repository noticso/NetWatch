import type { StatusTone } from '../components/ui/StatusBadge';
import type { MonitoringJob } from '../types/scheduler';

/** Job state comes from `paused` only — independent of host reachability. */
export const jobStatusDisplay = (job: Pick<MonitoringJob, 'paused'>): { tone: StatusTone; label: string } =>
  (job.paused ? { tone: 'unknown', label: 'Paused' } : { tone: 'running', label: 'Active' });

/** Hostname when known, otherwise the IP address. */
export const jobLabel = (job: Pick<MonitoringJob, 'hostname' | 'ip_address'>) => job.hostname ?? job.ip_address;

export function jobsByHost(jobs: MonitoringJob[]): Map<number, MonitoringJob> {
  return new Map(jobs.map((job) => [job.host_id, job]));
}

export function sortJobs(jobs: MonitoringJob[]): MonitoringJob[] {
  return [...jobs].sort((a, b) => jobLabel(a).localeCompare(jobLabel(b)) || a.ip_address.localeCompare(b.ip_address));
}
