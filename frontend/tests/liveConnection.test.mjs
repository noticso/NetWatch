import assert from 'node:assert/strict';
import { afterEach, beforeEach, test } from 'node:test';
import { connectLive, getLiveUrl } from '../api/liveConnection.ts';

const originalWebSocket = globalThis.WebSocket;
let sockets;
let stop;

beforeEach((t) => {
  sockets = [];
  t.mock.timers.enable({ apis: ['setTimeout'] });
  globalThis.WebSocket = class {
    onopen = null;
    onclose = null;
    onerror = null;
    closed = false;
    constructor(url) { this.url = url; sockets.push(this); }
    close() { this.closed = true; }
  };
});

afterEach(() => {
  stop?.();
  stop = undefined;
  globalThis.WebSocket = originalWebSocket;
});

test('uses the proxy path and matches HTTP or HTTPS transport', () => {
  assert.equal(getLiveUrl('http://localhost:5173'), 'ws://localhost:5173/backend-api/ws');
  assert.equal(getLiveUrl('https://netwatch.example'), 'wss://netwatch.example/backend-api/ws');
});

test('opens one connection and reports its real open event', (t) => {
  const states = [];
  stop = connectLive('ws://test/ws', (status) => states.push(status));
  assert.deepEqual(states, ['connecting']);
  t.mock.timers.tick(0);
  assert.equal(sockets.length, 1);
  sockets[0].onopen();
  assert.deepEqual(states, ['connecting', 'connected']);
  t.mock.timers.tick(10000);
  assert.equal(sockets.length, 1);
});

test('backs off after failures and resets the delay after recovery', (t) => {
  stop = connectLive('ws://test/ws', () => {});
  t.mock.timers.tick(0);
  sockets[0].onclose();
  t.mock.timers.tick(999);
  assert.equal(sockets.length, 1);
  t.mock.timers.tick(1);
  sockets[1].onclose();
  t.mock.timers.tick(1999);
  assert.equal(sockets.length, 2);
  t.mock.timers.tick(1);
  sockets[2].onopen();
  sockets[2].onclose();
  t.mock.timers.tick(1000);
  assert.equal(sockets.length, 4);
});

test('times out a pending handshake and retries', (t) => {
  const states = [];
  stop = connectLive('ws://test/ws', (status) => states.push(status));
  t.mock.timers.tick(0);
  t.mock.timers.tick(10000);
  assert.equal(sockets[0].closed, true);
  assert.equal(states.at(-1), 'reconnecting');
  t.mock.timers.tick(1000);
  assert.equal(sockets.length, 2);
});

test('handles error followed by close without scheduling duplicate retries', (t) => {
  stop = connectLive('ws://test/ws', () => {});
  t.mock.timers.tick(0);
  const closeHandler = sockets[0].onclose;
  sockets[0].onerror();
  closeHandler();
  t.mock.timers.tick(1000);
  assert.equal(sockets.length, 2);
});

test('cleanup closes the connection and prevents retries and late updates', (t) => {
  const states = [];
  stop = connectLive('ws://test/ws', (status) => states.push(status));
  t.mock.timers.tick(0);
  const lateOpen = sockets[0].onopen;
  stop();
  lateOpen();
  t.mock.timers.tick(60000);
  assert.equal(sockets[0].closed, true);
  assert.equal(sockets.length, 1);
  assert.deepEqual(states, ['connecting']);
});

test('immediate cleanup prevents the StrictMode probe from opening a socket', (t) => {
  stop = connectLive('ws://test/ws', () => {});
  stop();
  t.mock.timers.tick(0);
  assert.equal(sockets.length, 0);
});

test('notification messages invalidate the count only while the connection is active', (t) => {
  let refreshes = 0;
  stop = connectLive('ws://test/ws', () => {}, () => refreshes++);
  t.mock.timers.tick(0);
  sockets[0].onopen();
  const message = { data: JSON.stringify({ event: 'NOTIFICATION_UPDATE', data: {
    host_id: 1, timestamp: '2026-12-11T12:00:00Z', new_notifications: 2,
  } }) };
  sockets[0].onmessage({ data: 'invalid' });
  assert.equal(refreshes, 0);
  sockets[0].onmessage(message);
  assert.equal(refreshes, 1);
  const lateMessage = sockets[0].onmessage;
  stop();
  lateMessage(message);
  assert.equal(refreshes, 1);
});

test('forwards every message to the raw listener from the single socket', (t) => {
  const received = [];
  stop = connectLive('ws://test/ws', () => {}, undefined, (raw) => received.push(raw));
  t.mock.timers.tick(0);
  sockets[0].onopen();
  sockets[0].onmessage({ data: '{"event":"ICMP_UPDATE"}' });
  assert.deepEqual(received, ['{"event":"ICMP_UPDATE"}']);
  assert.equal(sockets.length, 1);
});
