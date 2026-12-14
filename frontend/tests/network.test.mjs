import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { formatLinkSpeed, getNetworkInterfaces, getPrimaryNetwork } from '../api/network.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });

const eth = { name: 'eth0', ip_address: '192.168.1.20', netmask: '255.255.255.0', subnet: '192.168.1.0/24', mac_address: null, speed: 0, mtu: 1500 };

test('loads interfaces and the primary network', async () => {
  const urls = [];
  globalThis.fetch = async (url) => { urls.push(url); return Response.json(url.endsWith('/primary') ? eth : [eth]); };
  assert.deepEqual(await getNetworkInterfaces(), [eth]);
  assert.deepEqual(await getPrimaryNetwork(), eth);
  assert.deepEqual(urls, ['/backend-api/network/interfaces', '/backend-api/network/primary']);
});

test('a 404 primary network means none detected, other errors still fail', async () => {
  globalThis.fetch = async () => Response.json({ detail: 'Primary network not found' }, { status: 404 });
  assert.equal(await getPrimaryNetwork(), null);
  globalThis.fetch = async () => Response.json({ detail: 'boom' }, { status: 500 });
  await assert.rejects(getPrimaryNetwork());
});

test('rejects malformed interfaces', async () => {
  globalThis.fetch = async () => Response.json([{ ...eth, speed: '1000' }]);
  await assert.rejects(getNetworkInterfaces());
});

test('speed zero is not available, others are formatted', () => {
  assert.equal(formatLinkSpeed(0), null);
  assert.equal(formatLinkSpeed(100), '100 Mbps');
  assert.equal(formatLinkSpeed(1000), '1 Gbps');
  assert.equal(formatLinkSpeed(2500), '2500 Mbps');
});
