import type { TCPScanResponse } from '../types/tcp';
import { apiRequest, isCount, isNullableString, isRecord } from './client.ts';
import { validateTarget } from '../utils/validation.ts';

export const MAX_SCAN_PORTS = 100;

export function validateScanTimeout(timeout: number): string | null {
  return timeout > 0 && timeout <= 5 ? null : 'Timeout must be greater than 0 and at most 5 seconds.';
}

const isPort = (value: unknown) => isRecord(value) && isCount(value.port) && typeof value.status === 'string'
  && isNullableString(value.service) && isNullableString(value.banner);
const isResponse = (value: unknown): value is TCPScanResponse =>
  isRecord(value) && typeof value.host === 'string' && Array.isArray(value.ports) && value.ports.every(isPort);

export function runTCPScan(host: string, ports: number[], timeout: number, signal?: AbortSignal): Promise<TCPScanResponse> {
  const error = validateTarget(host) ?? validateScanTimeout(timeout)
    ?? (ports.length < 1 || ports.length > MAX_SCAN_PORTS ? `Scan between 1 and ${MAX_SCAN_PORTS} ports.` : null);
  if (error) return Promise.reject(new Error(error));
  return apiRequest('/tcp/scan', {
    method: 'POST', body: { host: host.trim(), ports, timeout }, signal,
    timeoutMs: 5 * 60 * 1000, action: 'run the port scan', validate: isResponse,
  });
}
