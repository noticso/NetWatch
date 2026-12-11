import type { Host } from '../types/host';
import type { ActiveAlert } from '../types/alert';
import type { ICMPMeasurement } from '../types/history';
import { getHosts } from './hosts.ts';
import { getActiveAlerts } from './alerts.ts';
import { getICMPHistory } from './history.ts';
import { mapWithConcurrency } from '../utils/concurrency.ts';
import { deriveHostStatus, type HostStatus } from '../utils/hostStatus.ts';

export interface HostOverview {
  host: Host;
  status: HostStatus;
  alerts: ActiveAlert[];
  /** null when the host has no stored measurement or it could not be loaded. */
  latest: ICMPMeasurement | null;
}

// The backend has no aggregated host-status endpoint, so the latest measurement
// is requested per host with bounded concurrency.
export async function getHostOverviews(signal?: AbortSignal): Promise<HostOverview[]> {
  const [hosts, alerts] = await Promise.all([getHosts(signal), getActiveAlerts(signal)]);
  const latest = await mapWithConcurrency(hosts, 6, (host) =>
    getICMPHistory(host.id, 1, signal).then((items) => items[0] ?? null));
  return hosts.map((host, index) => {
    const hostAlerts = alerts.filter((alert) => alert.host_id === host.id);
    return { host, alerts: hostAlerts, latest: latest[index], status: deriveHostStatus(hostAlerts, latest[index]) };
  });
}
