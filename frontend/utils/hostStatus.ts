import type { StatusTone } from '../components/ui/StatusBadge';
import type { ActiveAlert } from '../types/alert';
import type { ICMPMeasurement } from '../types/history';

export type HostStatus = 'critical' | 'warning' | 'online' | 'offline' | 'unknown';

/**
 * Derived only from backend data: an open alert wins (severity decided by the
 * backend), otherwise the latest stored ICMP measurement. No measurement → unknown.
 */
export function deriveHostStatus(alerts: ActiveAlert[], latest: ICMPMeasurement | null | undefined): HostStatus {
  if (alerts.some((alert) => alert.severity === 'CRITICAL')) return 'critical';
  if (alerts.length > 0) return 'warning';
  if (!latest) return 'unknown';
  return latest.packets_received > 0 ? 'online' : 'offline';
}

export const hostStatusDisplay: Record<HostStatus, { tone: StatusTone; label: string }> = {
  critical: { tone: 'critical', label: 'Critical' },
  warning: { tone: 'warning', label: 'Warning' },
  online: { tone: 'success', label: 'Online' },
  offline: { tone: 'critical', label: 'Offline' },
  unknown: { tone: 'unknown', label: 'Unknown' },
};

export const hostStatusOrder: Record<HostStatus, number> = { critical: 0, offline: 1, warning: 2, online: 3, unknown: 4 };
