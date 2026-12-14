import type { Host } from '../types/host';
import type { LatestICMPSummary } from '../types/history';
import { getHosts } from './hosts.ts';
import { getLatestICMPSummary } from './history.ts';

/** Latest stored figures shown in tables. rtt_avg null means no reply. */
export interface LatestMeasurement { timestamp: string; packet_loss: number; rtt_avg: number | null }

/** Host row for tables: backend host status plus the latest latency/loss figures. */
export interface HostOverview {
  host: Host;
  /** null when the host has never been measured. */
  latest: LatestMeasurement | null;
}

/** A summary without timestamp (or loss) is a host never measured: no figures, not zeros. */
export function toLatestMeasurement(item: LatestICMPSummary | undefined): LatestMeasurement | null {
  if (!item || item.timestamp === null || item.packet_loss === null) return null;
  return { timestamp: item.timestamp, packet_loss: item.packet_loss, rtt_avg: item.rtt_avg };
}

/** Joins GET /hosts (reachability, severity) with GET /history/icmp/latest by host_id. */
export function joinLatest(hosts: Host[], summary: LatestICMPSummary[]): HostOverview[] {
  const byHost = new Map(summary.map((item) => [item.host_id, item]));
  return hosts.map((host) => ({ host, latest: toLatestMeasurement(byHost.get(host.id)) }));
}

export async function getHostOverviews(signal?: AbortSignal): Promise<HostOverview[]> {
  const [hosts, summary] = await Promise.all([getHosts(signal), getLatestICMPSummary(signal)]);
  return joinLatest(hosts, summary);
}

/** Applies a fresh GET /hosts (status only) while keeping already loaded measurements. */
export function mergeHostStatus(items: HostOverview[], hosts: Host[]): HostOverview[] | null {
  const latest = new Map(items.map((item) => [item.host.id, item.latest]));
  if (hosts.some((host) => !latest.has(host.id))) return null; // new hosts need their measurement
  return hosts.map((host) => ({ host, latest: latest.get(host.id) ?? null }));
}
