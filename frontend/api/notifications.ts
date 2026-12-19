import type { AppNotification } from '../types/notification';
import { ApiError, apiRequest, arrayOf, isCount, isId, isRecord, isTimestamp } from './client.ts';

export async function markAllNotificationsRead(signal?: AbortSignal): Promise<number> {
  const data = await apiRequest('/notifications/read-all', {
    method: 'POST', signal, action: 'mark all notifications as read',
    validate: (value): value is { updated_count: number } => isRecord(value) && isCount(value.updated_count),
    invalidMessage: 'Invalid bulk-read confirmation.',
  });
  return data.updated_count;
}

export async function markNotificationRead(id: number, signal?: AbortSignal): Promise<'read' | 'not-unread'> {
  if (!isId(id)) throw new Error('Invalid notification ID.');
  try {
    await apiRequest(`/notifications/${id}/read`, {
      method: 'POST', signal, action: 'mark notification as read',
      validate: (value): value is { notification_id: number; read_at: string } =>
        isRecord(value) && value.notification_id === id && isTimestamp(value.read_at),
      invalidMessage: 'Invalid read confirmation.',
    });
    return 'read';
  } catch (error) {
    // Another client may already have read it, or it may no longer exist.
    if (error instanceof ApiError && error.status === 404) return 'not-unread';
    throw error;
  }
}

function isNotification(value: unknown): value is AppNotification {
  return isRecord(value) && isId(value.id) && isId(value.alert_id)
    && (value.event_type === 'TRIGGER' || value.event_type === 'RESOLVE')
    && typeof value.message === 'string' && isTimestamp(value.created_at)
    && (value.read_at === null || isTimestamp(value.read_at))
    && isId(value.host_id) && typeof value.ip_address === 'string';
}

export function getRecentNotifications(signal?: AbortSignal): Promise<AppNotification[]> {
  return getNotifications({ limit: 5 }, signal);
}

export async function getNotifications(
  { limit = 100, unreadOnly = false }: { limit?: number; unreadOnly?: boolean } = {},
  signal?: AbortSignal,
): Promise<AppNotification[]> {
  if (!Number.isInteger(limit) || limit < 1 || limit > 500) throw new Error('Invalid notification limit.');
  return apiRequest('/notifications', {
    query: { limit, unread_only: unreadOnly ? true : undefined },
    signal, action: 'load notifications', validate: arrayOf(isNotification),
    invalidMessage: 'Invalid notification list.',
  });
}

export async function getUnreadCount(signal?: AbortSignal): Promise<number> {
  const data = await apiRequest('/notifications/unread/count', {
    signal, action: 'load notification count',
    validate: (value): value is { count: number } => isRecord(value) && isCount(value.count),
    invalidMessage: 'Invalid notification count.',
  });
  return data.count;
}
