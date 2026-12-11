import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { getHosts } from '../api/hosts.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });

test('requests the host endpoint and preserves nullable hostnames', async () => {
  const hosts = [{ id: 1, ip_address: '192.0.2.1', hostname: null, reachability: 'UNKNOWN', severity: null }];
  const controller = new AbortController();
  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/backend-api/hosts');
    assert.equal(options.signal, controller.signal);
    assert.equal(options.headers.Accept, 'application/json');
    return Response.json(hosts);
  };
  assert.deepEqual(await getHosts(controller.signal), hosts);
});

test('accepts an empty list as successful data', async () => {
  globalThis.fetch = async () => Response.json([]);
  assert.deepEqual(await getHosts(), []);
});

test('rejects unsuccessful HTTP responses', async () => {
  globalThis.fetch = async () => new Response('Unavailable', { status: 503 });
  await assert.rejects(getHosts(), /HTTP 503/);
});

test('rejects incompatible response shapes instead of showing an empty list', async () => {
  for (const payload of [{ hosts: [] }, [null], [{ id: '1', ip_address: '192.0.2.1', hostname: null, reachability: 'ONLINE', severity: null }],
    [{ id: 1, ip_address: '192.0.2.1', hostname: null }], [{ id: 1, ip_address: '192.0.2.1', hostname: null, reachability: 'UP', severity: null }],
    [{ id: 1, ip_address: '192.0.2.1', hostname: null, reachability: 'ONLINE', severity: 'INFO' }]]) {
    globalThis.fetch = async () => Response.json(payload);
    await assert.rejects(getHosts(), /invalid host list/);
  }
});

test('rejects non-JSON responses', async () => {
  globalThis.fetch = async () => new Response('<html>Not an API response</html>');
  await assert.rejects(getHosts(), SyntaxError);
});

test('propagates connection failures', async () => {
  globalThis.fetch = async () => { throw new TypeError('Failed to fetch'); };
  await assert.rejects(getHosts(), /Failed to fetch/);
});

test('propagates cancellation', async () => {
  const controller = new AbortController();
  controller.abort();
  globalThis.fetch = async (_url, options) => {
    options.signal.throwIfAborted();
    throw new Error('Expected an aborted signal');
  };
  await assert.rejects(getHosts(controller.signal), { name: 'AbortError' });
});
