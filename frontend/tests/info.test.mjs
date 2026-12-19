import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { getBackendInfo } from '../api/info.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });

const info = { name: 'NetWatch', version: '0.1.0', api_version: '0.1.0', python_version: '3.12.4', os: 'Linux', os_release: '6.8.0', architecture: 'x86_64', sqlite_version: '3.45.1' };

test('loads backend information from GET /info', async () => {
  globalThis.fetch = async (url) => { assert.equal(url, '/backend-api/info'); return Response.json(info); };
  assert.deepEqual(await getBackendInfo(), info);
});

test('rejects missing or null fields', async () => {
  for (const bad of [{ ...info, api_version: undefined }, { ...info, os_release: null }, null]) {
    globalThis.fetch = async () => Response.json(bad);
    await assert.rejects(getBackendInfo());
  }
});
