import type { Host } from '../types/host';

function isHost(value: unknown): value is Host {
  if (typeof value !== 'object' || value === null) return false;
  const host = value as Record<string, unknown>;
  return Number.isInteger(host.id) && typeof host.ip_address === 'string'
    && (host.hostname === null || typeof host.hostname === 'string');
}

export async function getHosts(signal?: AbortSignal): Promise<Host[]> {
  const response = await fetch('/backend-api/hosts', {
    signal,
    headers: { Accept: 'application/json' },
  });
  if (!response.ok) {
    throw new Error(`Unable to load hosts (HTTP ${response.status}).`);
  }
  const data: unknown = await response.json();
  if (!Array.isArray(data) || !data.every(isHost)) {
    throw new Error('The server returned an invalid host list.');
  }
  return data;
}
