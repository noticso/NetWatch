import type { HostOverview } from '../api/hostOverview';
import type { ActiveAlert } from '../types/alert';

export interface HostCounts { total: number; online: number; offline: number; unknown: number }

export function countHosts(items: HostOverview[]): HostCounts {
  const counts = { total: items.length, online: 0, offline: 0, unknown: 0 };
  for (const { host } of items) {
    if (host.reachability === 'ONLINE') counts.online++;
    else if (host.reachability === 'OFFLINE') counts.offline++;
    else counts.unknown++;
  }
  return counts;
}

export interface NetworkStats {
  /** Hosts whose latest measurement is included. */
  measuredHosts: number;
  /** Mean of the latest average RTT of hosts that replied; null when none replied. */
  avgLatency: number | null;
  /** Mean of the latest packet loss of measured hosts; null when nothing was measured. */
  avgPacketLoss: number | null;
}

/** Aggregates the latest stored measurement of each host; missing data stays null, never 0. */
export function networkStats(items: HostOverview[]): NetworkStats {
  const measured = items.flatMap(({ latest }) => (latest ? [latest] : []));
  const latencies = measured.flatMap(({ rtt_avg }) => (rtt_avg === null ? [] : [rtt_avg]));
  const mean = (values: number[]) => (values.length === 0 ? null : values.reduce((sum, value) => sum + value, 0) / values.length);
  return { measuredHosts: measured.length, avgLatency: mean(latencies), avgPacketLoss: mean(measured.map(({ packet_loss }) => packet_loss)) };
}

export function recentAlerts(alerts: ActiveAlert[], count: number): ActiveAlert[] {
  return [...alerts].sort((a, b) => Date.parse(b.triggered_at) - Date.parse(a.triggered_at)).slice(0, count);
}
