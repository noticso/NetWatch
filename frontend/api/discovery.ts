import type { AdvancedDiscoveredHost, DiscoveredHost, DiscoveryMethod, NetworkScan, NetworkScanHost } from '../types/discovery';
import { apiRequest, arrayOf, isId, isNullableNumber, isNullableString, isRecord, isTimestamp } from './client.ts';

export interface DiscoveryOptions {
  /** Per-host timeout in seconds (backend: > 0 and ≤ 5). */
  timeout: number;
  /** Concurrent workers (backend: 1–50). */
  maxWorkers: number;
  /** Advanced only: up to 20 TCP ports used as reachability probes. */
  tcpPorts?: number[];
}

export function validateDiscoveryOptions({ timeout, maxWorkers, tcpPorts }: DiscoveryOptions): string | null {
  if (!(timeout > 0 && timeout <= 5)) return 'Timeout must be greater than 0 and at most 5 seconds.';
  if (!Number.isInteger(maxWorkers) || maxWorkers < 1 || maxWorkers > 50) return 'Workers must be a whole number between 1 and 50.';
  if (tcpPorts && tcpPorts.length > 20) return 'Use at most 20 TCP probe ports.';
  return null;
}

// hostname/vendor default to null on the backend; tolerate a missing key as null.
const isOptionalString = (value: unknown) => value === undefined || isNullableString(value);
const isMethod = (value: unknown): value is DiscoveryMethod => value === 'ICMP' || value === 'ARP' || value === 'TCP';
const isDiscovered = (value: unknown): value is DiscoveredHost =>
  isRecord(value) && typeof value.ip === 'string' && typeof value.rtt === 'number' && isOptionalString(value.hostname);
const isAdvanced = (value: unknown): value is AdvancedDiscoveredHost =>
  isRecord(value) && typeof value.ip === 'string' && isNullableString(value.mac)
  && isNullableNumber(value.rtt) && isOptionalString(value.hostname) && isOptionalString(value.vendor)
  && isMethod(value.discovery_method);

// A full /24 sweep can take minutes; the request is synchronous on the backend.
const DISCOVERY_TIMEOUT_MS = 10 * 60 * 1000;

export function runDiscovery(options: DiscoveryOptions, signal?: AbortSignal): Promise<DiscoveredHost[]> {
  const error = validateDiscoveryOptions(options);
  if (error) return Promise.reject(new Error(error));
  return apiRequest('/discovery/local', {
    method: 'POST', body: { timeout: options.timeout, max_workers: options.maxWorkers }, signal,
    timeoutMs: DISCOVERY_TIMEOUT_MS, action: 'run the network discovery', validate: arrayOf(isDiscovered),
  });
}

export function runAdvancedDiscovery(options: DiscoveryOptions, signal?: AbortSignal): Promise<AdvancedDiscoveredHost[]> {
  const error = validateDiscoveryOptions(options);
  if (error) return Promise.reject(new Error(error));
  return apiRequest('/discovery/local/advanced', {
    method: 'POST',
    body: { timeout: options.timeout, max_workers: options.maxWorkers, tcp_ports: options.tcpPorts?.length ? options.tcpPorts : null },
    signal, timeoutMs: DISCOVERY_TIMEOUT_MS, action: 'run the advanced discovery', validate: arrayOf(isAdvanced),
  });
}

const isScan = (value: unknown): value is NetworkScan =>
  isRecord(value) && isId(value.id) && isTimestamp(value.timestamp) && typeof value.subnet === 'string'
  && typeof value.max_workers === 'number' && typeof value.timeout === 'number';

export function getNetworkScans(limit = 20, signal?: AbortSignal): Promise<NetworkScan[]> {
  if (!Number.isInteger(limit) || limit < 1 || limit > 500) throw new Error('Invalid history limit.');
  return apiRequest('/history/network', { query: { limit }, signal, action: 'load discovery history', validate: arrayOf(isScan) });
}

const isScanHost = (value: unknown): value is NetworkScanHost =>
  isRecord(value) && isId(value.host_id) && typeof value.ip_address === 'string' && isNullableString(value.hostname)
  && isNullableNumber(value.rtt) && isNullableString(value.mac) && isMethod(value.discovery_method);

export function getNetworkScanHosts(scanId: number, signal?: AbortSignal): Promise<NetworkScanHost[]> {
  if (!isId(scanId)) throw new Error('Invalid scan ID.');
  return apiRequest(`/history/network/${scanId}`, { signal, action: 'load discovery results', validate: arrayOf(isScanHost) });
}
