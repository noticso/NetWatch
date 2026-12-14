import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { ApiError } from '../api/client.ts';
import { createHost, deleteHost, describeHostConflict, updateHostname } from '../api/hosts.ts';
import { validateHostname, validateIPv4 } from '../utils/validation.ts';
import { navigationItems } from '../navigation.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });
const host = (hostname = null) => ({ id: 20, ip_address: '192.0.2.20', hostname, reachability: 'UNKNOWN', severity: null });

test('creates, renames and deletes hosts through the real endpoints', async () => {
  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/backend-api/hosts');
    assert.equal(options.method, 'POST');
    assert.deepEqual(JSON.parse(options.body), { ip_address: '192.0.2.20', hostname: 'nas.local' });
    return Response.json(host('nas.local'), { status: 201 });
  };
  assert.equal((await createHost(' 192.0.2.20 ', ' nas.local ')).hostname, 'nas.local');

  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/backend-api/hosts/192.0.2.20');
    assert.equal(options.method, 'PATCH');
    assert.deepEqual(JSON.parse(options.body), { hostname: null });
    return Response.json(host());
  };
  assert.equal((await updateHostname('192.0.2.20', '   ')).hostname, null);

  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/backend-api/hosts/192.0.2.20');
    assert.equal(options.method, 'DELETE');
    return new Response(null, { status: 204 });
  };
  assert.equal(await deleteHost('192.0.2.20'), undefined);
});

test('validates input before contacting the backend', async () => {
  globalThis.fetch = async () => assert.fail('Unexpected request');
  await assert.rejects(createHost('192.0.2.300', ''), /valid IPv4/);
  await assert.rejects(createHost('192.0.2.20', 'bad name!'), /valid hostname/);
  await assert.rejects(updateHostname('192.0.2.20', '192.0.2.20'), /empty instead/);
  assert.equal(validateIPv4('10.0.0.1'), null);
  for (const bad of ['', '10.0.0', '10.0.0.256', 'host']) assert.notEqual(validateIPv4(bad), null);
  assert.equal(validateHostname(''), null);
  assert.equal(validateHostname('router-1.lan'), null);
});

test('explains 409 conflicts from the backend', async () => {
  for (const detail of ['Host has associated monitoring jobs', 'Host has dependent records', 'Host already exists']) {
    globalThis.fetch = async () => Response.json({ detail }, { status: 409 });
    const error = await deleteHost('192.0.2.20').catch((failure) => failure);
    assert.ok(error instanceof ApiError);
    assert.ok(describeHostConflict(error).length > 0);
    assert.notEqual(describeHostConflict(error), detail);
  }
  assert.equal(describeHostConflict(new ApiError(404, 'x', 'Host not found')), null);
});

test('the Scheduler section is no longer in the navigation', () => {
  assert.equal(navigationItems.some(({ path }) => path === '/scheduler'), false);
});
