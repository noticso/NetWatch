// Single entry point for REST calls to the FastAPI backend.
// The base path is proxied by Vite in development (see vite.config.ts).
export const API_BASE = (import.meta.env?.VITE_API_BASE as string | undefined) ?? '/backend-api';

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string | null;

  constructor(status: number, message: string, detail: string | null = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

type Method = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';

export interface RequestOptions<T> {
  method?: Method;
  query?: Record<string, string | number | boolean | undefined>;
  body?: unknown;
  signal?: AbortSignal;
  /** Aborts the request after this many milliseconds. */
  timeoutMs?: number;
  /** Human-readable action used in error messages, e.g. "load hosts". */
  action: string;
  /** Runtime check of the response shape; the backend contract is never assumed. */
  validate: (data: unknown) => data is T;
  invalidMessage?: string;
}

// FastAPI errors are {"detail": string} or {"detail": [{msg: ...}]} for validation;
// Pydantic prefixes custom validator messages with "Value error, ".
function readDetail(data: unknown): string | null {
  if (typeof data !== 'object' || data === null || !('detail' in data)) return null;
  const { detail } = data as { detail: unknown };
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => (typeof item === 'object' && item !== null && 'msg' in item ? String(item.msg).replace(/^Value error, /, '') : null))
      .filter((msg): msg is string => msg !== null);
    return messages.length > 0 ? messages.join('; ') : null;
  }
  return null;
}

export function buildUrl(path: string, query?: RequestOptions<unknown>['query']): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined) params.set(key, String(value));
  }
  const search = params.toString();
  return `${API_BASE}${path}${search ? `?${search}` : ''}`;
}

export async function apiRequest<T>(path: string, options: RequestOptions<T>): Promise<T> {
  const { method = 'GET', query, body, timeoutMs, action, validate } = options;
  let signal = options.signal;
  let timer: ReturnType<typeof setTimeout> | undefined;
  if (timeoutMs !== undefined) {
    const timeoutController = new AbortController();
    timer = setTimeout(() => timeoutController.abort(new DOMException('Request timed out.', 'TimeoutError')), timeoutMs);
    signal = signal ? AbortSignal.any([signal, timeoutController.signal]) : timeoutController.signal;
  }

  const headers: Record<string, string> = { Accept: 'application/json' };
  // GET is fetch's default; it is left implicit and never cached.
  const init: RequestInit = method === 'GET' ? { signal, headers, cache: 'no-store' } : { method, signal, headers };
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    init.body = JSON.stringify(body);
  }

  try {
    const response = await fetch(buildUrl(path, query), init);
    if (!response.ok) {
      const detail = readDetail(await response.json().catch(() => null));
      throw new ApiError(response.status, `Unable to ${action} (HTTP ${response.status}).`, detail);
    }
    // 204 No Content (e.g. DELETE /hosts/{ip}) has no body to parse.
    const data: unknown = response.status === 204 ? undefined : await response.json();
    if (!validate(data)) throw new Error(options.invalidMessage ?? `The server returned an invalid response while trying to ${action}.`);
    return data;
  } finally {
    clearTimeout(timer);
  }
}

// Small reusable guards for response validation.
export const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value);
export const isId = (value: unknown): value is number =>
  typeof value === 'number' && Number.isSafeInteger(value) && value > 0;
export const isCount = (value: unknown): value is number =>
  typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
export const isTimestamp = (value: unknown): value is string =>
  typeof value === 'string' && Number.isFinite(Date.parse(value));
export const isNullableNumber = (value: unknown): value is number | null =>
  value === null || (typeof value === 'number' && Number.isFinite(value));
export const isNullableString = (value: unknown): value is string | null =>
  value === null || typeof value === 'string';
export const arrayOf = <T>(guard: (item: unknown) => item is T) =>
  (value: unknown): value is T[] => Array.isArray(value) && value.every(guard);
