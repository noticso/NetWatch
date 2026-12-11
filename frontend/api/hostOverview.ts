import type { Host } from '../types/host';
import type { ICMPMeasurement } from '../types/history';
import { getHosts } from './hosts.ts';
import { getActiveAlerts } from './alerts.ts';
import { getICMPHistory } from './history.ts';
import { mapWithConcurrency } from '../utils/concurrency.ts';
import { highestSeverity, reachabilityOf, type AlertSeverity, type Reachability } from '../utils/hostStatus.ts';

/** Host row as consumed by the UI. Pages depend only on this shape. */
export interface HostOverview {
  host: Host;
  reachability: Reachability;
  severity: AlertSeverity | null;
  activeAlertCount: number;
  /** null when the host has never been measured. */
  latest: Pick<ICMPMeasurement, 'timestamp' | 'packets_received' | 'packet_loss' | 'rtt_avg'> | null;
}

// TEMPORARY ADAPTER — the backend (steps 14.23–14.30) will expose host status
// directly. Until then this is the only place that assembles it: one request
// for hosts, one for active alerts, and the latest measurement per host with
// bounded concurrency. Replace the body with the new endpoint when available.
export async function getHostOverviews(signal?: AbortSignal): Promise<HostOverview[]> {
  const [hosts, alerts] = await Promise.all([getHosts(signal), getActiveAlerts(signal)]);
  const latest = await mapWithConcurrency(hosts, 6, (host) =>
    getICMPHistory(host.id, 1, signal).then((items) => items[0] ?? null));
  return hosts.map((host, index) => {
    const hostAlerts = alerts.filter((alert) => alert.host_id === host.id);
    return {
      host,
      latest: latest[index],
      reachability: reachabilityOf(latest[index]),
      severity: highestSeverity(hostAlerts),
      activeAlertCount: hostAlerts.length,
    };
  });
}
