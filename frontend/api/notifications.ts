import type { AppNotification } from '../types/notification';

export async function markAllNotificationsRead(signal?: AbortSignal): Promise<number> {
  const response = await fetch('/backend-api/notifications/read-all', {
    method: 'POST', signal, headers: { Accept: 'application/json' },
  });
  if (!response.ok) throw new Error(`Unable to mark all notifications as read (HTTP ${response.status}).`);
  const data: unknown = await response.json();
  if (typeof data !== 'object' || data === null || !('updated_count' in data)
    || typeof data.updated_count !== 'number' || !Number.isSafeInteger(data.updated_count)
    || data.updated_count < 0) throw new Error('Invalid bulk-read confirmation.');
  return data.updated_count;
}

export async function markNotificationRead(id: number, signal?: AbortSignal): Promise<'read' | 'not-unread'> {
  if (!Number.isSafeInteger(id) || id <= 0) throw new Error('Invalid notification ID.');
  const response = await fetch(`/backend-api/notifications/${id}/read`, {
    method: 'POST', signal, headers: { Accept: 'application/json' },
  });
  // Another client may already have read it, or it may no longer exist.
  if (response.status === 404) return 'not-unread';
  if (!response.ok) throw new Error(`Unable to mark notification as read (HTTP ${response.status}).`);
  const data: unknown = await response.json();
  if (typeof data !== 'object' || data === null
    || !('notification_id' in data) || data.notification_id !== id
    || !('read_at' in data) || typeof data.read_at !== 'string'
    || !Number.isFinite(Date.parse(data.read_at))) throw new Error('Invalid read confirmation.');
  return 'read';
}

function isNotification(value: unknown): value is AppNotification {
  if (typeof value !== 'object' || value === null) return false;
  const item = value as Record<string, unknown>;
  return typeof item.id === 'number' && Number.isSafeInteger(item.id) && item.id > 0
    && typeof item.alert_id === 'number' && Number.isSafeInteger(item.alert_id) && item.alert_id > 0
    && (item.event_type === 'TRIGGER' || item.event_type === 'RESOLVE')
    && typeof item.message === 'string'
    && typeof item.created_at === 'string' && Number.isFinite(Date.parse(item.created_at))
    && (item.read_at === null || (typeof item.read_at === 'string' && Number.isFinite(Date.parse(item.read_at))));
}

export async function getRecentNotifications(signal?: AbortSignal): Promise<AppNotification[]> {
  return getNotifications({ limit: 5 }, signal);
}

export async function getNotifications(
  { limit = 100, unreadOnly = false }: { limit?: number; unreadOnly?: boolean } = {},
  signal?: AbortSignal,
): Promise<AppNotification[]> {
  if (!Number.isInteger(limit) || limit < 1 || limit > 500) throw new Error('Invalid notification limit.');
  const query = new URLSearchParams({ limit: String(limit) });
  if (unreadOnly) query.set('unread_only', 'true');
  const response = await fetch(`/backend-api/notifications?${query}`, {
    signal,
    cache: 'no-store',
    headers: { Accept: 'application/json' },
  });
  if (!response.ok) throw new Error(`Unable to load notifications (HTTP ${response.status}).`);
  const data: unknown = await response.json();
  if (!Array.isArray(data) || !data.every(isNotification)) throw new Error('Invalid notification list.');
  return data;
}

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
