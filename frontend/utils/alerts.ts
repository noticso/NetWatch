import type { StatusTone } from '../components/ui/StatusBadge';
import type { ActiveAlert } from '../types/alert';

export function severityBadge(severity: string): { tone: StatusTone; label: string } {
  if (severity === 'CRITICAL') return { tone: 'critical', label: 'Critical' };
  if (severity === 'WARNING') return { tone: 'warning', label: 'Warning' };
  return { tone: 'unknown', label: severity };
}

export interface ActiveAlertFilter { severity: 'all' | 'CRITICAL' | 'WARNING'; acknowledged: 'all' | 'yes' | 'no' }

/** Resolution and acknowledgement are independent: an alert can be acknowledged and still active. */
export function resolutionBadge(alert: { resolved_at: string | null }): { tone: StatusTone; label: string } {
  return alert.resolved_at ? { tone: 'success', label: 'Resolved' } : { tone: 'critical', label: 'Active' };
}

export function acknowledgementBadge(alert: { acknowledged_at: string | null }): { tone: StatusTone; label: string } {
  return alert.acknowledged_at ? { tone: 'info', label: 'Acknowledged' } : { tone: 'unknown', label: 'Not acknowledged' };
}

export function filterActiveAlerts(alerts: ActiveAlert[], filter: ActiveAlertFilter): ActiveAlert[] {
  return alerts.filter((alert) => (filter.severity === 'all' || alert.severity === filter.severity)
    && (filter.acknowledged === 'all' || (alert.acknowledged_at !== null) === (filter.acknowledged === 'yes')));
}

export function summarizeAlerts(alerts: ActiveAlert[]) {
  return {
    total: alerts.length,
    critical: alerts.filter((alert) => alert.severity === 'CRITICAL').length,
    warning: alerts.filter((alert) => alert.severity === 'WARNING').length,
    unacknowledged: alerts.filter((alert) => alert.acknowledged_at === null).length,
  };
}

export function formatDuration(fromIso: string, toIso: string): string {
  const seconds = Math.max(0, Math.round((Date.parse(toIso) - Date.parse(fromIso)) / 1000));
  if (seconds < 60) return `${seconds} s`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  if (hours < 48) return `${hours} h ${minutes % 60} min`;
  return `${Math.floor(hours / 24)} d ${hours % 24} h`;
}

/** Strictly positive integer from the URL, or null (the backend would answer 422). */
export function parseAlertId(value: string | undefined): number | null {
  return value && /^[1-9]\d*$/.test(value) ? Number(value) : null;
}
