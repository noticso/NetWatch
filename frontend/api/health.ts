export async function checkApiHealth(signal?: AbortSignal): Promise<void> {
  const response = await fetch('/backend-api/health', {
    signal,
    cache: 'no-store',
    headers: { Accept: 'application/json' },
  });
  if (!response.ok) throw new Error(`Health check failed (HTTP ${response.status}).`);
  const data: unknown = await response.json();
  if (typeof data !== 'object' || data === null
    || !('status' in data) || data.status !== 'ok'
    || !('service' in data) || data.service !== 'NetWatch') {
    throw new Error('Unexpected health response.');
  }
}
