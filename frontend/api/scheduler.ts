import type { MonitoringJob, MonitoringJobRequest, MonitoringJobUpdateRequest } from '../types/scheduler';
import { apiRequest, arrayOf, isId, isRecord, isTimestamp, isNullableString } from './client.ts';
import { validateInterval, validateTarget } from '../utils/validation.ts';

const isNullableTimestamp = (value: unknown) => value === null || isTimestamp(value);

export function isJob(value: unknown): value is MonitoringJob {
  return isRecord(value) && typeof value.id === 'string' && isId(value.host_id)
    && typeof value.ip_address === 'string' && isNullableString(value.hostname)
    && typeof value.interval === 'number' && Number.isInteger(value.interval)
    && typeof value.paused === 'boolean'
    && isNullableTimestamp(value.last_run_time) && isNullableTimestamp(value.next_run_time);
}

const jobPath = (ipAddress: string) => `/scheduler/jobs/${encodeURIComponent(ipAddress)}`;

function rejectInvalidInterval(interval: number): Promise<never> | null {
  const error = validateInterval(interval);
  return error ? Promise.reject(new Error(error)) : null;
}

export function getMonitoringJobs(signal?: AbortSignal): Promise<MonitoringJob[]> {
  return apiRequest('/scheduler/jobs', { signal, action: 'load monitoring jobs', validate: arrayOf(isJob) });
}

/**
 * Creates the job for a target (hostname or IPv4). The backend resolves it to
 * an IP; posting an already monitored IP updates that job and keeps its pause state.
 */
export function createMonitoringJob(hostname: string, interval: number, signal?: AbortSignal): Promise<MonitoringJob> {
  const targetError = validateTarget(hostname);
  if (targetError) return Promise.reject(new Error(targetError));
  const body: MonitoringJobRequest = { hostname: hostname.trim(), interval };
  return rejectInvalidInterval(interval) ?? apiRequest('/scheduler/jobs', {
    method: 'POST', body, signal, action: 'start monitoring', validate: isJob,
  });
}

/** Changes the interval; a paused job stays paused. */
export function updateMonitoringJobInterval(ipAddress: string, interval: number, signal?: AbortSignal): Promise<MonitoringJob> {
  const body: MonitoringJobUpdateRequest = { interval };
  return rejectInvalidInterval(interval) ?? apiRequest(jobPath(ipAddress), {
    method: 'PATCH', body, signal, action: 'change the monitoring interval', validate: isJob,
  });
}

export function pauseMonitoringJob(ipAddress: string, signal?: AbortSignal): Promise<MonitoringJob> {
  return apiRequest(`${jobPath(ipAddress)}/pause`, { method: 'POST', signal, action: 'pause monitoring', validate: isJob });
}

export function resumeMonitoringJob(ipAddress: string, signal?: AbortSignal): Promise<MonitoringJob> {
  return apiRequest(`${jobPath(ipAddress)}/resume`, { method: 'POST', signal, action: 'resume monitoring', validate: isJob });
}

/** Removes the job only: the host and its history are kept. */
export function deleteMonitoringJob(ipAddress: string, signal?: AbortSignal): Promise<unknown> {
  return apiRequest(jobPath(ipAddress), {
    method: 'DELETE', signal, action: 'stop monitoring',
    validate: (value): value is { status: 'removed'; ip_address: string } => isRecord(value) && value.status === 'removed',
  });
}

/** Replaces or appends a job returned by the backend (one row per IP, never duplicated). */
export function upsertJob(list: MonitoringJob[], job: MonitoringJob): MonitoringJob[] {
  const index = list.findIndex((item) => item.ip_address === job.ip_address);
  if (index === -1) return [...list, job];
  const next = [...list];
  next[index] = job;
  return next;
}
