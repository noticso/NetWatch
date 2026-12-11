import type { Host } from '../types/host';
import { apiRequest, arrayOf, isId, isNullableString, isRecord } from './client.ts';

function isHost(value: unknown): value is Host {
  return isRecord(value) && isId(value.id) && typeof value.ip_address === 'string'
    && isNullableString(value.hostname)
    && (value.reachability === 'ONLINE' || value.reachability === 'OFFLINE' || value.reachability === 'UNKNOWN')
    && (value.severity === null || value.severity === 'WARNING' || value.severity === 'CRITICAL');
}

export function getHosts(signal?: AbortSignal): Promise<Host[]> {
  return apiRequest('/hosts', {
    signal, action: 'load hosts', validate: arrayOf(isHost),
    invalidMessage: 'The server returned an invalid host list.',
  });
}

export function getHost(ipAddress: string, signal?: AbortSignal): Promise<Host> {
  return apiRequest(`/hosts/${encodeURIComponent(ipAddress)}`, { signal, action: 'load host', validate: isHost });
}
