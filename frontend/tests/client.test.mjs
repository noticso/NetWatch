import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { ApiError, apiRequest, buildUrl } from '../api/client.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });
const anything = (value) => value !== undefined;

test('builds URLs under the proxy base and skips undefined query values', () => {
  assert.equal(buildUrl('/hosts'), '/backend-api/hosts');
  assert.equal(buildUrl('/history/icmp', { limit: 10, host: undefined, flag: false }), '/backend-api/history/icmp?limit=10&flag=false');
});

test('sends JSON bodies with the given method', async () => {
  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/backend-api/tcp/scan');
    assert.equal(options.method, 'POST');
    assert.equal(options.headers['Content-Type'], 'application/json');
    assert.deepEqual(JSON.parse(options.body), { host: '192.0.2.1', ports: [22] });
    return Response.json({ ok: true });
  };
  await apiRequest('/tcp/scan', { method: 'POST', body: { host: '192.0.2.1', ports: [22] }, action: 'scan', validate: anything });
});

test('exposes status and FastAPI detail on HTTP errors', async () => {
  globalThis.fetch = async () => Response.json({ detail: 'Host not found' }, { status: 404 });
  await assert.rejects(apiRequest('/hosts/x', { action: 'load host', validate: anything }),
    (error) => error instanceof ApiError && error.status === 404 && error.detail === 'Host not found');
  globalThis.fetch = async () => Response.json({ detail: [{ msg: 'Value error, Invalid IPv4 address or hostname' }] }, { status: 422 });
  await assert.rejects(apiRequest('/x', { action: 'test', validate: () => true }),
    (error) => error.detail === 'Invalid IPv4 address or hostname');
  globalThis.fetch = async () => Response.json({ detail: [{ msg: 'too long' }, { msg: 'bad port' }] }, { status: 422 });
  await assert.rejects(apiRequest('/tcp/scan', { action: 'scan', validate: anything }),
    (error) => error instanceof ApiError && error.detail === 'too long; bad port');
  globalThis.fetch = async () => new Response('oops', { status: 500 });
  await assert.rejects(apiRequest('/x', { action: 'do x', validate: anything }),
    (error) => error instanceof ApiError && error.detail === null && /HTTP 500/.test(error.message));
});

test('rejects responses that fail validation', async () => {
  globalThis.fetch = async () => Response.json({ unexpected: true });
  await assert.rejects(apiRequest('/x', { action: 'do x', validate: Array.isArray, invalidMessage: 'Bad shape.' }), /Bad shape/);
});

test('aborts requests after the timeout', async () => {
  globalThis.fetch = (_url, options) => new Promise((_resolve, reject) => {
    options.signal.addEventListener('abort', () => reject(options.signal.reason));
  });
  await assert.rejects(apiRequest('/slow', { action: 'wait', validate: anything, timeoutMs: 10 }), { name: 'TimeoutError' });
});
