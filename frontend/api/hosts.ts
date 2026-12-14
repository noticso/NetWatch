import type { Host } from '../types/host';
import { ApiError, apiRequest, arrayOf, isId, isNullableString, isRecord } from './client.ts';
import { validateHostname, validateIPv4 } from '../utils/validation.ts';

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

const hostPath = (ipAddress: string) => `/hosts/${encodeURIComponent(ipAddress)}`;
/** Empty input clears the hostname. */
const normalizeHostname = (hostname: string) => hostname.trim() || null;

/** POST /hosts → 201; 409 when the IP is already registered. */
export function createHost(ipAddress: string, hostname: string, signal?: AbortSignal): Promise<Host> {
  const error = validateIPv4(ipAddress) ?? validateHostname(hostname);
  if (error) return Promise.reject(new Error(error));
  return apiRequest('/hosts', {
    method: 'POST', body: { ip_address: ipAddress.trim(), hostname: normalizeHostname(hostname) }, signal,
    action: 'add the host', validate: isHost,
  });
}

/** PATCH /hosts/{ip}; an empty hostname removes it. */
export function updateHostname(ipAddress: string, hostname: string, signal?: AbortSignal): Promise<Host> {
  const error = validateHostname(hostname);
  if (error) return Promise.reject(new Error(error));
  return apiRequest(hostPath(ipAddress), {
    method: 'PATCH', body: { hostname: normalizeHostname(hostname) }, signal,
    action: 'update the hostname', validate: isHost,
  });
}

/** DELETE /hosts/{ip} → 204; 409 when a monitoring job or stored records depend on the host. */
export function deleteHost(ipAddress: string, signal?: AbortSignal): Promise<void> {
  return apiRequest(hostPath(ipAddress), {
    method: 'DELETE', signal, action: 'delete the host',
    validate: (value): value is undefined => value === undefined,
  });
}

/** User-facing explanation of a refused host operation. */
export function describeHostConflict(error: unknown): string | null {
  if (!(error instanceof ApiError) || error.status !== 409) return null;
  if (error.detail === 'Host has associated monitoring jobs') return 'This host has a monitoring job (active or paused). Delete the job in Monitoring first.';
  if (error.detail === 'Host has dependent records') return 'This host has stored measurements, scans or alerts, so the backend keeps it to preserve its history.';
  if (error.detail === 'Host already exists') return 'A host with this IP address is already registered.';
  return error.detail ?? 'The backend refused the operation because of a conflict.';
}
