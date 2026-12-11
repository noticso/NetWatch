export interface MonitoringJob {
  id: string;
  /** The target exactly as submitted: an IPv4 address or a hostname. */
  hostname: string;
  interval: number;
  next_run_time: string | null;
}
