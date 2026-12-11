import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { getUnreadCount } from '../api/notifications.ts';
import { isNotificationUpdate } from '../api/liveConnection.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });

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
