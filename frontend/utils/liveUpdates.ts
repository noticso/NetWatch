import type { HostOverview } from '../api/hostOverview';
import type { ICMPUpdate } from '../api/liveEvents';
import type { ICMPMeasurement } from '../types/history';
import { reachabilityOf } from './hostStatus.ts';

/**
 * Applies an ICMP_UPDATE to the host rows. Returns null when the host is not
 * known yet (the caller should re-read it via REST). Older events never
 * overwrite a newer measurement.
 */
export function applyICMPUpdate(items: HostOverview[], update: ICMPUpdate): HostOverview[] | null {
  const index = items.findIndex((item) => item.host.id === update.host_id);
  if (index === -1) return null;
  const current = items[index];
  if (current.latest && Date.parse(current.latest.timestamp) >= Date.parse(update.timestamp)) return items;
  const latest = { timestamp: update.timestamp, ...update.statistics };
  const next = [...items];
  next[index] = { ...current, latest, reachability: reachabilityOf(latest) };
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
