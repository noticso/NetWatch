import { apiRequest } from './client.ts';
import { isICMPStatistics, type ICMPStatistics } from './liveEvents.ts';
import { validateTarget } from '../utils/validation.ts';

/** One on-demand ICMP measurement; the backend stores it and broadcasts ICMP_UPDATE. */
export function runICMPCheck(hostname: string, signal?: AbortSignal): Promise<ICMPStatistics> {
  const error = validateTarget(hostname);
  if (error) return Promise.reject(new Error(error));
  return apiRequest('/monitoring/icmp', {
    method: 'POST', body: { hostname: hostname.trim() }, signal, timeoutMs: 60000,
    action: 'run the ICMP check', validate: isICMPStatistics,
  });
}
