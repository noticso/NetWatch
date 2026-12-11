import { isCount, isId, isNullableNumber, isRecord, isTimestamp } from './client.ts';

export interface ICMPStatistics {
  packets_sent: number;
  packets_received: number;
  packets_lost: number;
  packet_loss: number;
  rtt_min: number | null;
  rtt_max: number | null;
  rtt_avg: number | null;
}

export interface ICMPUpdate {
  host_id: number;
  hostname: string;
  ip_address: string;
  timestamp: string;
  statistics: ICMPStatistics;
}

export interface AlertUpdate {
  host_id: number;
  hostname: string;
  ip_address: string;
  timestamp: string;
  alerts: unknown[];
}

export type LiveEvent =
  | { event: 'ICMP_UPDATE'; data: ICMPUpdate }
  | { event: 'ALERT_UPDATE'; data: AlertUpdate };

export function isICMPStatistics(value: unknown): value is ICMPStatistics {
  return isRecord(value) && isCount(value.packets_sent) && isCount(value.packets_received)
    && isCount(value.packets_lost) && typeof value.packet_loss === 'number'
    && isNullableNumber(value.rtt_min) && isNullableNumber(value.rtt_max) && isNullableNumber(value.rtt_avg);
}

function hasHostFields(data: Record<string, unknown>) {
  return isId(data.host_id) && typeof data.hostname === 'string'
    && typeof data.ip_address === 'string' && isTimestamp(data.timestamp);
}

/** Parses the ICMP and alert events sent by the backend WebSocket; anything else is ignored. */
export function parseLiveEvent(raw: unknown): LiveEvent | null {
  if (typeof raw !== 'string') return null;
  let message: unknown;
  try { message = JSON.parse(raw); } catch { return null; }
  if (!isRecord(message) || !isRecord(message.data) || !hasHostFields(message.data)) return null;
  const { data } = message;
  if (message.event === 'ICMP_UPDATE' && isICMPStatistics(data.statistics)) return { event: 'ICMP_UPDATE', data: data as unknown as ICMPUpdate };
  if (message.event === 'ALERT_UPDATE' && Array.isArray(data.alerts)) return { event: 'ALERT_UPDATE', data: data as unknown as AlertUpdate };
  return null;
}
