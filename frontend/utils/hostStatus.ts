import type { StatusTone } from '../components/ui/StatusBadge';
import type { ActiveAlert } from '../types/alert';

// Reachability and alert severity are deliberately separate: a host can be
// OFFLINE before the backend's failure threshold opens an alert.

export type Reachability = 'ONLINE' | 'OFFLINE' | 'UNKNOWN';
export type AlertSeverity = 'WARNING' | 'CRITICAL';

/** From one ICMP result: any reply means ONLINE, no measurement means UNKNOWN. */
export function reachabilityOf(latest: { packets_received: number } | null | undefined): Reachability {
  if (!latest) return 'UNKNOWN';
  return latest.packets_received > 0 ? 'ONLINE' : 'OFFLINE';
}

/** Highest severity among open alerts as assigned by the backend; null when none are open. */
export function highestSeverity(alerts: ActiveAlert[]): AlertSeverity | null {
  if (alerts.some((alert) => alert.severity === 'CRITICAL')) return 'CRITICAL';
  return alerts.some((alert) => alert.severity === 'WARNING') ? 'WARNING' : null;
}

export const reachabilityDisplay: Record<Reachability, { tone: StatusTone; label: string }> = {
  ONLINE: { tone: 'success', label: 'Online' },
  OFFLINE: { tone: 'critical', label: 'Offline' },
  UNKNOWN: { tone: 'unknown', label: 'Unknown' },
};

export const severityDisplay: Record<AlertSeverity, { tone: StatusTone; label: string }> = {
  CRITICAL: { tone: 'critical', label: 'Critical' },
  WARNING: { tone: 'warning', label: 'Warning' },
};

export const reachabilityOrder: Record<Reachability, number> = { OFFLINE: 0, ONLINE: 1, UNKNOWN: 2 };
export const severityOrder = (severity: AlertSeverity | null) => (severity === 'CRITICAL' ? 0 : severity === 'WARNING' ? 1 : 2);
