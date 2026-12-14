import type { NetworkInterface } from '../types/network';
import { ApiError, apiRequest, arrayOf, isNullableString, isRecord } from './client.ts';

export const isNetworkInterface = (value: unknown): value is NetworkInterface =>
  isRecord(value) && typeof value.name === 'string' && typeof value.ip_address === 'string'
  && typeof value.netmask === 'string' && typeof value.subnet === 'string' && isNullableString(value.mac_address)
  && typeof value.speed === 'number' && typeof value.mtu === 'number';

export function getNetworkInterfaces(signal?: AbortSignal): Promise<NetworkInterface[]> {
  return apiRequest('/network/interfaces', { signal, action: 'load the network interfaces', validate: arrayOf(isNetworkInterface) });
}

/** Resolves to null when the backend reports no primary network (HTTP 404). */
export async function getPrimaryNetwork(signal?: AbortSignal): Promise<NetworkInterface | null> {
  try {
    return await apiRequest('/network/primary', { signal, action: 'load the primary network', validate: isNetworkInterface });
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

/** Speed 0 is "not reported", never shown as 0 Mbps. */
export function formatLinkSpeed(mbps: number): string | null {
  if (!(mbps > 0)) return null;
  return mbps >= 1000 && mbps % 1000 === 0 ? `${mbps / 1000} Gbps` : `${mbps} Mbps`;
}
