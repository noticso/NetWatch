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
}
