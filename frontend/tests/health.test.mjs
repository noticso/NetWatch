import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { checkApiHealth } from '../api/health.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });

test('accepts the real health contract and disables caching', async () => {
  const controller = new AbortController();
  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/backend-api/health');
    assert.equal(options.cache, 'no-store');
    assert.equal(options.signal, controller.signal);
    return Response.json({ status: 'ok', service: 'NetWatch' });
  };
  await checkApiHealth(controller.signal);
});

test('rejects HTTP errors even with a healthy-looking body', async () => {
  globalThis.fetch = async () => Response.json({ status: 'ok', service: 'NetWatch' }, { status: 503 });
  await assert.rejects(checkApiHealth(), /HTTP 503/);
});

test('rejects unexpected health payloads', async () => {
  for (const payload of [null, {}, { status: 'ok', service: 'Other' }, { status: 'error', service: 'NetWatch' }]) {
    globalThis.fetch = async () => Response.json(payload);
    await assert.rejects(checkApiHealth(), /Unexpected health response/);
  }
});

test('propagates network and cancellation failures', async () => {
  globalThis.fetch = async () => { throw new TypeError('Network failure'); };
  await assert.rejects(checkApiHealth(), /Network failure/);
  const controller = new AbortController();
  controller.abort();
  globalThis.fetch = async (_url, options) => options.signal.throwIfAborted();
  await assert.rejects(checkApiHealth(controller.signal), { name: 'AbortError' });
});
