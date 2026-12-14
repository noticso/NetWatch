/** GET/POST/PATCH /scheduler/jobs (Step 14.25). Jobs are persisted by the backend. */
export interface MonitoringJob {
  id: string;
  host_id: number;
  /** Canonical IPv4 address: the job's identity for every operation. */
  ip_address: string;
  hostname: string | null;
  /** Seconds between runs (10–86400). */
  interval: number;
  /** Job state; never derive it from next_run_time. */
  paused: boolean;
  /** Last recorded completion, even if the check failed; null if never run. */
  last_run_time: string | null;
  next_run_time: string | null;
}

export interface MonitoringJobRequest { hostname: string; interval?: number }
export interface MonitoringJobUpdateRequest { interval: number }
