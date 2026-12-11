import { ApiError } from '../api/client.ts';

/** User-facing text for a failed request, preferring the backend's own detail. */
export function describeError(error: unknown, fallback: string): string {
  // 502/503/504 come from the dev proxy (or a reverse proxy) when the backend is down.
  if (error instanceof ApiError && !error.detail && [502, 503, 504].includes(error.status)) return `${fallback}: the backend is not reachable.`;
  if (error instanceof ApiError) return error.detail ? `${fallback}: ${error.detail}` : `${fallback} (HTTP ${error.status}).`;
  if (error instanceof DOMException && error.name === 'TimeoutError') return `${fallback}: the backend did not answer in time.`;
  if (error instanceof TypeError) return `${fallback}: the backend is not reachable.`;
  if (error instanceof Error && error.message) return `${fallback}: ${error.message}`;
  return `${fallback}.`;
}
