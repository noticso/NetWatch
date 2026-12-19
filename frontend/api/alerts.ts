import type { ActiveAlert, AlertConfig, AlertDetail, AlertHistoryEntry } from '../types/alert';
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

/** Active or resolved alert. Rejects with ApiError 404 when it does not exist. */
export function getAlert(alertId: number, signal?: AbortSignal): Promise<AlertDetail> {
  if (!isId(alertId)) return Promise.reject(new Error('Invalid alert ID.'));
  return apiRequest(`/alerts/${alertId}`, {
    signal, action: 'load the alert',
    validate: (value): value is AlertDetail => isAlertHistoryEntry(value) && isRecord(value) && value.id === alertId,
  });
}

export interface AcknowledgeResult { alert_id: number; acknowledged_at: string }

/** 404 means the alert is resolved, already acknowledged or missing. */
export function acknowledgeAlert(alertId: number, signal?: AbortSignal): Promise<AcknowledgeResult> {
  if (!isId(alertId)) return Promise.reject(new Error('Invalid alert ID.'));
  return apiRequest(`/alerts/${alertId}/acknowledge`, {
    method: 'POST', signal, action: 'acknowledge the alert',
    validate: (value): value is AcknowledgeResult => isRecord(value) && value.alert_id === alertId && isTimestamp(value.acknowledged_at),
  });
}

/** Column defaults of the alert_config table (data/schema.sql). */
export const DEFAULT_ALERT_CONFIG: AlertConfig = { latency_threshold: 100, packet_loss_threshold: 25, failure_threshold: 3, recovery_threshold: 3 };

/** Mirrors the backend AlertConfig schema; returns field → message. */
export function validateAlertConfig(config: AlertConfig): Partial<Record<keyof AlertConfig, string>> {
  const errors: Partial<Record<keyof AlertConfig, string>> = {};
  if (!Number.isFinite(config.latency_threshold) || config.latency_threshold <= 0) errors.latency_threshold = 'Must be greater than 0 ms.';
  if (!Number.isFinite(config.packet_loss_threshold) || config.packet_loss_threshold <= 0 || config.packet_loss_threshold > 100) errors.packet_loss_threshold = 'Must be greater than 0 and at most 100%.';
  if (!Number.isInteger(config.failure_threshold) || config.failure_threshold < 1) errors.failure_threshold = 'Must be a whole number of at least 1.';
  if (!Number.isInteger(config.recovery_threshold) || config.recovery_threshold < 1) errors.recovery_threshold = 'Must be a whole number of at least 1.';
  return errors;
}

const isConfig = (value: unknown): value is AlertConfig => isRecord(value)
  && typeof value.latency_threshold === 'number' && typeof value.packet_loss_threshold === 'number'
  && typeof value.failure_threshold === 'number' && typeof value.recovery_threshold === 'number';

export function getAlertConfig(signal?: AbortSignal): Promise<AlertConfig> {
  return apiRequest('/alerts/config', { signal, action: 'load the alert configuration', validate: isConfig });
}

export function updateAlertConfig(config: AlertConfig, signal?: AbortSignal): Promise<AlertConfig> {
  const errors = Object.values(validateAlertConfig(config));
  if (errors.length > 0) return Promise.reject(new Error(errors[0]));
  return apiRequest('/alerts/config', { method: 'PUT', body: config, signal, action: 'save the alert configuration', validate: isConfig });
}
