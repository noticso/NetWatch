import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { getUnreadCount, getRecentNotifications, getNotifications, markNotificationRead, markAllNotificationsRead } from '../api/notifications.ts';
import { isNotificationUpdate } from '../api/liveConnection.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });

test('filters unread notifications on the server and applies a bounded result limit', async () => {
  globalThis.fetch = async (url) => {
    assert.equal(url, '/backend-api/notifications?limit=25&unread_only=true');
    return Response.json([]);
  };
  assert.deepEqual(await getNotifications({ limit: 25, unreadOnly: true }), []);
  globalThis.fetch = async (url) => {
    assert.equal(url, '/backend-api/notifications?limit=100');
    return Response.json([]);
  };
  await getNotifications();
});

test('rejects unsupported list limits without requesting the API', async () => {
  globalThis.fetch = async () => { assert.fail('Unexpected request'); };
  for (const limit of [0, -1, 501, 1.5, Number.NaN]) {
    await assert.rejects(getNotifications({ limit }), /Invalid notification limit/);
  }
});

test('marks all unread notifications with one POST, independent of the visible list', async () => {
  const controller = new AbortController();
  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/backend-api/notifications/read-all');
    assert.equal(options.method, 'POST');
    assert.equal(options.body, undefined);
    assert.equal(options.signal, controller.signal);
    return Response.json({ updated_count: 600 });
  };
  assert.equal(await markAllNotificationsRead(controller.signal), 600);
  globalThis.fetch = async () => Response.json({ updated_count: 0 });
  assert.equal(await markAllNotificationsRead(), 0);
});

test('rejects invalid bulk confirmations and failed requests', async () => {
  for (const payload of [null, {}, { updated_count: -1 }, { updated_count: '3' }, { updated_count: 1.5 }]) {
    globalThis.fetch = async () => Response.json(payload);
    await assert.rejects(markAllNotificationsRead(), /Invalid bulk-read confirmation/);
  }
  globalThis.fetch = async () => new Response('', { status: 503 });
  await assert.rejects(markAllNotificationsRead(), /HTTP 503/);
  globalThis.fetch = async () => { throw new TypeError('Connection lost'); };
  await assert.rejects(markAllNotificationsRead(), /Connection lost/);
});

const notification = {
  id: 2, alert_id: 1, event_type: 'TRIGGER', message: 'Test alert',
  created_at: '2026-12-11T12:00:00Z', read_at: null, host_id: 4, ip_address: '192.0.2.4',
};

test('marks only the requested notification read with POST and validates confirmation', async () => {
  const controller = new AbortController();
  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/backend-api/notifications/2/read');
    assert.equal(options.method, 'POST');
    assert.equal(options.signal, controller.signal);
    return Response.json({ notification_id: 2, read_at: '2026-12-11T12:05:00Z' });
  };
  assert.equal(await markNotificationRead(2, controller.signal), 'read');
});

test('handles notifications read elsewhere without claiming a new successful write', async () => {
  globalThis.fetch = async () => new Response('', { status: 404 });
  assert.equal(await markNotificationRead(2), 'not-unread');
});

test('rejects invalid IDs before sending a write', async () => {
  globalThis.fetch = async () => { assert.fail('Unexpected write'); };
  for (const id of [0, -1, 1.5, '2', Number.NaN]) {
    await assert.rejects(markNotificationRead(id), /Invalid notification ID/);
  }
});

test('does not confirm malformed write responses or server errors', async () => {
  for (const payload of [null, {}, { notification_id: 3, read_at: '2026-12-11T12:05:00Z' },
    { notification_id: 2, read_at: 'invalid' }]) {
    globalThis.fetch = async () => Response.json(payload);
    await assert.rejects(markNotificationRead(2), /Invalid read confirmation/);
  }
  globalThis.fetch = async () => new Response('', { status: 500 });
  await assert.rejects(markNotificationRead(2), /HTTP 500/);
});

test('propagates uncertain write outcomes and cancellation', async () => {
  globalThis.fetch = async () => { throw new TypeError('Connection lost'); };
  await assert.rejects(markNotificationRead(2), /Connection lost/);
  const controller = new AbortController();
  controller.abort();
  globalThis.fetch = async (_url, options) => options.signal.throwIfAborted();
  await assert.rejects(markNotificationRead(2, controller.signal), { name: 'AbortError' });
});

test('loads only five recent notifications and preserves backend order and read state', async () => {
  const items = [notification, { ...notification, id: 1, event_type: 'RESOLVE', read_at: '2026-12-11T12:01:00Z' }];
  const controller = new AbortController();
  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/backend-api/notifications?limit=5');
    assert.equal(options.signal, controller.signal);
    assert.equal(options.cache, 'no-store');
    assert.equal(options.method, undefined); // GET only; opening never marks items read.
    return Response.json(items);
  };
  assert.deepEqual(await getRecentNotifications(controller.signal), items);
});

test('accepts an empty notification list', async () => {
  globalThis.fetch = async () => Response.json([]);
  assert.deepEqual(await getRecentNotifications(), []);
});

test('rejects invalid notification fields and timestamps', async () => {
  for (const payload of [null, {}, [null], [{ ...notification, id: '2' }],
    [{ ...notification, event_type: 'OTHER' }], [{ ...notification, created_at: 'bad-date' }],
    [{ ...notification, read_at: false }]]) {
    globalThis.fetch = async () => Response.json(payload);
    await assert.rejects(getRecentNotifications(), /Invalid notification list/);
  }
});

test('reports notification-list HTTP and network errors', async () => {
  globalThis.fetch = async () => new Response('', { status: 503 });
  await assert.rejects(getRecentNotifications(), /HTTP 503/);
  globalThis.fetch = async () => { throw new TypeError('Network failure'); };
  await assert.rejects(getRecentNotifications(), /Network failure/);
});

test('reads the exact unread total, including zero, without caching', async () => {
  const controller = new AbortController();
  for (const count of [0, 3, 125]) {
    globalThis.fetch = async (url, options) => {
      assert.equal(url, '/backend-api/notifications/unread/count');
      assert.equal(options.cache, 'no-store');
      assert.equal(options.signal, controller.signal);
      return Response.json({ count });
    };
    assert.equal(await getUnreadCount(controller.signal), count);
  }
});

test('does not turn a failed count request into zero', async () => {
  globalThis.fetch = async () => new Response('', { status: 500 });
  await assert.rejects(getUnreadCount(), /HTTP 500/);
  globalThis.fetch = async () => { throw new TypeError('Network failure'); };
  await assert.rejects(getUnreadCount(), /Network failure/);
});

test('rejects invalid counts', async () => {
  for (const payload of [null, {}, { count: -1 }, { count: 1.5 }, { count: '3' }, { count: 1e20 }]) {
    globalThis.fetch = async () => Response.json(payload);
    await assert.rejects(getUnreadCount(), /Invalid notification count/);
  }
});

test('recognizes the backend notification event contract', () => {
  assert.equal(isNotificationUpdate(JSON.stringify({ event: 'NOTIFICATION_UPDATE', data: {
    host_id: 1, timestamp: '2026-12-11T12:00:00Z', new_notifications: 2,
  } })), true);
});

test('ignores malformed and unrelated live messages', () => {
  for (const message of [null, 'invalid', 'null', '{}',
    JSON.stringify({ event: 'ICMP_UPDATE', data: {} }),
    JSON.stringify({ event: 'NOTIFICATION_UPDATE', data: { new_notifications: -1 } })]) {
    assert.equal(isNotificationUpdate(message), false);
  }
});
