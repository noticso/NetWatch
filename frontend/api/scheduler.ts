import type { MonitoringJob } from '../types/scheduler';
import { apiRequest, arrayOf, isRecord, isTimestamp } from './client.ts';
import { validateInterval, validateTarget } from '../utils/validation.ts';

function isJob(value: unknown): value is MonitoringJob {
  return isRecord(value) && typeof value.id === 'string' && typeof value.hostname === 'string'
    && typeof value.interval === 'number' && Number.isInteger(value.interval)
    && (value.next_run_time === null || isTimestamp(value.next_run_time));
}

export function getMonitoringJobs(signal?: AbortSignal): Promise<MonitoringJob[]> {
  return apiRequest('/scheduler/jobs', { signal, action: 'load monitoring jobs', validate: arrayOf(isJob) });
}

/** Creates (or replaces) the periodic ICMP job for a target. */
export function createMonitoringJob(hostname: string, interval: number, signal?: AbortSignal): Promise<MonitoringJob> {
  const targetError = validateTarget(hostname);
  const intervalError = validateInterval(interval);
  if (targetError || intervalError) return Promise.reject(new Error(targetError ?? intervalError ?? 'Invalid job.'));
  return apiRequest('/scheduler/jobs', {
    method: 'POST', body: { hostname: hostname.trim(), interval }, signal, action: 'start monitoring', validate: isJob,
  });
}

export function deleteMonitoringJob(hostname: string, signal?: AbortSignal): Promise<unknown> {
  return apiRequest(`/scheduler/jobs/${encodeURIComponent(hostname)}`, {
    method: 'DELETE', signal, action: 'stop monitoring',
    validate: (value): value is { status: string } => isRecord(value) && value.status === 'removed',
  });
}
