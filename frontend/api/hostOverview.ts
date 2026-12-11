import type { Host } from '../types/host';
import type { ICMPMeasurement } from '../types/history';
import { getHosts } from './hosts.ts';
import { getICMPHistory } from './history.ts';
import { mapWithConcurrency } from '../utils/concurrency.ts';

export type LatestMeasurement = Pick<ICMPMeasurement, 'timestamp' | 'packets_received' | 'packet_loss' | 'rtt_avg'>;

/** Host row for tables: backend host status plus the latest latency/loss figures. */
export interface HostOverview {
  host: Host;
  /** null when the host has never been measured. */
  latest: LatestMeasurement | null;
}

/**
 * GET /hosts carries reachability and severity but not latency or packet loss,
 * so the latest ICMP measurement is still read per host (bounded concurrency)
 * for the views that display those figures.
 */
export async function getHostOverviews(signal?: AbortSignal): Promise<HostOverview[]> {
  const hosts = await getHosts(signal);
  const latest = await mapWithConcurrency(hosts, 6, (host) =>
    getICMPHistory(host.id, 1, signal).then((items) => items[0] ?? null));
  return hosts.map((host, index) => ({ host, latest: latest[index] }));
}

/** Applies a fresh GET /hosts (status only) while keeping already loaded measurements. */
export function mergeHostStatus(items: HostOverview[], hosts: Host[]): HostOverview[] | null {
  const latest = new Map(items.map((item) => [item.host.id, item.latest]));
  if (hosts.some((host) => !latest.has(host.id))) return null; // new hosts need their measurement
  return hosts.map((host) => ({ host, latest: latest.get(host.id) ?? null }));
}
