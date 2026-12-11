export async function getUnreadCount(signal?: AbortSignal): Promise<number> {
  const response = await fetch('/backend-api/notifications/unread/count', {
    signal,
    cache: 'no-store',
    headers: { Accept: 'application/json' },
  });
  if (!response.ok) throw new Error(`Unable to load notification count (HTTP ${response.status}).`);
  const data: unknown = await response.json();
  if (typeof data !== 'object' || data === null || !('count' in data)
    || typeof data.count !== 'number' || !Number.isSafeInteger(data.count) || data.count < 0) {
    throw new Error('Invalid notification count.');
  }
  return data.count;
}
