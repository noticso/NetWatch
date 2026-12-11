export type Reachability = 'ONLINE' | 'OFFLINE' | 'UNKNOWN';
export type HostSeverity = 'WARNING' | 'CRITICAL';

/** GET /hosts and GET /hosts/{ip} (Step 14.23). Status fields are computed by the backend. */
export interface Host {
  id: number;
  ip_address: string;
  hostname: string | null;
  /** From the latest stored ICMP measurement. */
  reachability: Reachability;
  /** Highest severity among the host's open alerts; null when none are open. */
  severity: HostSeverity | null;
}
