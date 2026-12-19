import type { BackendInfo } from '../types/info';
import { apiRequest, isRecord } from './client.ts';

const FIELDS = ['name', 'version', 'api_version', 'python_version', 'os', 'os_release', 'architecture', 'sqlite_version'] as const;

export const isBackendInfo = (value: unknown): value is BackendInfo =>
  isRecord(value) && FIELDS.every((field) => typeof value[field] === 'string');

export function getBackendInfo(signal?: AbortSignal): Promise<BackendInfo> {
  return apiRequest('/info', { signal, action: 'load backend information', validate: isBackendInfo });
}
