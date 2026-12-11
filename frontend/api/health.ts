import { apiRequest, isRecord } from './client.ts';

export async function checkApiHealth(signal?: AbortSignal): Promise<void> {
  await apiRequest('/health', {
    signal, action: 'check backend health',
    validate: (data): data is { status: 'ok'; service: 'NetWatch' } =>
      isRecord(data) && data.status === 'ok' && data.service === 'NetWatch',
    invalidMessage: 'Unexpected health response.',
  });
}
