import type { ActiveAlert, AlertHistoryEntry } from '../types/alert';
import { apiRequest, arrayOf, isId, isRecord, isTimestamp } from './client.ts';

function isActiveAlert(value: unknown): value is ActiveAlert {
  return isRecord(value) && isId(value.id) && isId(value.host_id) && typeof value.alert_type === 'string'
    && typeof value.severity === 'string' && isTimestamp(value.triggered_at)
    && (value.acknowledged_at === null || isTimestamp(value.acknowledged_at));
}

function isAlertHistoryEntry(value: unknown): value is AlertHistoryEntry {
  return isActiveAlert(value) && isRecord(value)
    && (value.resolved_at === null || isTimestamp(value.resolved_at));
}

export function getActiveAlerts(signal?: AbortSignal): Promise<ActiveAlert[]> {
  return apiRequest('/alerts/active', { signal, action: 'load active alerts', validate: arrayOf(isActiveAlert) });
}

export function getAlertHistory(hostId: number, limit = 100, signal?: AbortSignal): Promise<AlertHistoryEntry[]> {
  if (!Number.isInteger(limit) || limit < 1 || limit > 500) throw new Error('Invalid history limit.');
  return apiRequest('/alerts/history', {
    query: { host_id: hostId, limit }, signal, action: 'load alert history', validate: arrayOf(isAlertHistoryEntry),
  });
}
