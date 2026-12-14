import type { HostOverview } from '../api/hostOverview';
import type { ICMPUpdate } from '../api/liveEvents';
import type { ICMPMeasurement } from '../types/history';

/**
 * Applies an ICMP_UPDATE's figures to the host rows. Reachability is not
 * derived here: the caller re-reads GET /hosts, which owns that rule.
 * Returns null when the host is unknown. Older events never overwrite newer data.
 */
export function applyICMPUpdate(items: HostOverview[], update: ICMPUpdate): HostOverview[] | null {
  const index = items.findIndex((item) => item.host.id === update.host_id);
  if (index === -1) return null;
  const current = items[index];
  if (current.latest && Date.parse(current.latest.timestamp) >= Date.parse(update.timestamp)) return items;
  const next = [...items];
  next[index] = { ...current, latest: { timestamp: update.timestamp, packet_loss: update.statistics.packet_loss, rtt_avg: update.statistics.rtt_avg } };
  return next;
}

/** Converts a live event into a stored-measurement row for charts. */
export function toMeasurement(update: ICMPUpdate): ICMPMeasurement {
  return { id: -Date.parse(update.timestamp), host_id: update.host_id, timestamp: update.timestamp, ...update.statistics };
}

/**
 * Appends a measurement to a chronological series (oldest → newest), dropping
 * duplicates and out-of-order points, and keeps at most `cap` points.
 */
export function appendMeasurement(series: ICMPMeasurement[], point: ICMPMeasurement, cap: number): ICMPMeasurement[] {
  const last = series[series.length - 1];
  if (last && Date.parse(last.timestamp) >= Date.parse(point.timestamp)) return series;
  const next = [...series, point];
  return next.length > cap ? next.slice(next.length - cap) : next;
}
