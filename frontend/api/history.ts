import type { ICMPMeasurement, LatestICMPSummary, TCPScan, TCPScanResult } from '../types/history';
import { apiRequest, arrayOf, isCount, isId, isNullableNumber, isNullableString, isRecord, isTimestamp } from './client.ts';

function checkLimit(limit: number) {
  if (!Number.isInteger(limit) || limit < 1 || limit > 500) throw new Error('Invalid history limit.');
}

function isMeasurement(value: unknown): value is ICMPMeasurement {
  return isRecord(value) && isId(value.id) && isId(value.host_id) && isTimestamp(value.timestamp)
    && isCount(value.packets_sent) && isCount(value.packets_received) && isCount(value.packets_lost)
    && typeof value.packet_loss === 'number' && isNullableNumber(value.rtt_min)
    && isNullableNumber(value.rtt_max) && isNullableNumber(value.rtt_avg);
}

const isLatestSummary = (value: unknown): value is LatestICMPSummary =>
  isRecord(value) && isId(value.host_id) && typeof value.ip_address === 'string'
  && (value.timestamp === null || isTimestamp(value.timestamp))
  && isNullableNumber(value.rtt_min) && isNullableNumber(value.rtt_max) && isNullableNumber(value.rtt_avg)
  && isNullableNumber(value.packet_loss);

/** Latest ICMP figures of every registered host in one request (ordered by host_id). */
export function getLatestICMPSummary(signal?: AbortSignal): Promise<LatestICMPSummary[]> {
  return apiRequest('/history/icmp/latest', { signal, action: 'load the latest ICMP results', validate: arrayOf(isLatestSummary) });
}

/** Newest first, as returned by the backend. */
export function getICMPHistory(hostId: number, limit = 100, signal?: AbortSignal): Promise<ICMPMeasurement[]> {
  checkLimit(limit);
  return apiRequest('/history/icmp', {
    query: { host_id: hostId, limit }, signal, action: 'load ICMP history', validate: arrayOf(isMeasurement),
  });
}

function isTCPScan(value: unknown): value is TCPScan {
  return isRecord(value) && isId(value.id) && isId(value.host_id) && isTimestamp(value.timestamp)
    && typeof value.timeout === 'number';
}

export function getTCPScans(hostId: number, limit = 100, signal?: AbortSignal): Promise<TCPScan[]> {
  checkLimit(limit);
  return apiRequest('/history/tcp', {
    query: { host_id: hostId, limit }, signal, action: 'load TCP scans', validate: arrayOf(isTCPScan),
  });
}

function isTCPResult(value: unknown): value is TCPScanResult {
  return isRecord(value) && isId(value.id) && isId(value.tcp_scan_id) && isCount(value.port)
    && typeof value.status === 'string' && isNullableString(value.banner) && isNullableString(value.service);
}

export function getTCPScanResults(scanId: number, signal?: AbortSignal): Promise<TCPScanResult[]> {
  if (!isId(scanId)) throw new Error('Invalid scan ID.');
  return apiRequest(`/history/tcp/${scanId}`, { signal, action: 'load TCP scan results', validate: arrayOf(isTCPResult) });
}
