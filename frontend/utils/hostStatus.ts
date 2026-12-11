import type { StatusTone } from '../components/ui/StatusBadge';
import type { HostSeverity, Reachability } from '../types/host';

// Reachability and severity are computed by the backend (GET /hosts) and kept
// separate: a host can be OFFLINE before an alert opens. This file only maps
// them to presentation.

export type { HostSeverity as AlertSeverity, Reachability } from '../types/host';

export const reachabilityDisplay: Record<Reachability, { tone: StatusTone; label: string }> = {
  ONLINE: { tone: 'success', label: 'Online' },
  OFFLINE: { tone: 'critical', label: 'Offline' },
  UNKNOWN: { tone: 'unknown', label: 'Unknown' },
};

export const severityDisplay: Record<HostSeverity, { tone: StatusTone; label: string }> = {
  CRITICAL: { tone: 'critical', label: 'Critical' },
  WARNING: { tone: 'warning', label: 'Warning' },
};

export const reachabilityOrder: Record<Reachability, number> = { OFFLINE: 0, ONLINE: 1, UNKNOWN: 2 };
export const severityOrder = (severity: HostSeverity | null) => (severity === 'CRITICAL' ? 0 : severity === 'WARNING' ? 1 : 2);
