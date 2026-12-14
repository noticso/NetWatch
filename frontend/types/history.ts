export interface ICMPMeasurement {
  id: number;
  host_id: number;
  timestamp: string;
  packets_sent: number;
  packets_received: number;
  packets_lost: number;
  packet_loss: number;
  rtt_min: number | null;
  rtt_max: number | null;
  rtt_avg: number | null;
}

/**
 * GET /history/icmp/latest item: one per registered host. A host never measured
 * has timestamp, RTT and packet_loss null; an unreachable one has RTT null and loss 100.
 */
export interface LatestICMPSummary {
  host_id: number;
  ip_address: string;
  timestamp: string | null;
  rtt_min: number | null;
  rtt_max: number | null;
  rtt_avg: number | null;
  packet_loss: number | null;
}

export interface TCPScan {
  id: number;
  host_id: number;
  timestamp: string;
  timeout: number;
}

export interface TCPScanResult {
  id: number;
  tcp_scan_id: number;
  port: number;
  status: string;
  banner: string | null;
  /** Conventional name for an open port, "unknown" if none; null when the port is not open. */
  service: string | null;
}
