import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { getNetworkScanHosts, runAdvancedDiscovery, runDiscovery, validateDiscoveryOptions } from '../api/discovery.ts';
import { fromLiveResult, fromScanHosts, withVendors } from '../utils/discoveryRows.ts';
import { parsePorts } from '../utils/ports.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });

test('standard discovery posts the backend parameters only', async () => {
  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/backend-api/discovery/local');
    assert.equal(options.method, 'POST');
    assert.deepEqual(JSON.parse(options.body), { timeout: 1, max_workers: 20 });
    return Response.json([{ ip: '192.0.2.10', rtt: 1.5 }]);
  };
  assert.deepEqual(await runDiscovery({ timeout: 1, maxWorkers: 20 }), [{ ip: '192.0.2.10', rtt: 1.5 }]);
});

test('advanced discovery sends probe ports or null for backend defaults', async () => {
  const bodies = [];
  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/backend-api/discovery/local/advanced');
    bodies.push(JSON.parse(options.body));
    return Response.json([{ ip: '192.0.2.10', mac: null, rtt: null, discovery_method: 'TCP' }]);
  };
  await runAdvancedDiscovery({ timeout: 1, maxWorkers: 20, tcpPorts: [22, 443] });
  await runAdvancedDiscovery({ timeout: 1, maxWorkers: 20 });
  assert.deepEqual(bodies.map((b) => b.tcp_ports), [[22, 443], null]);
});

test('rejects unknown discovery methods instead of displaying them', async () => {
  globalThis.fetch = async () => Response.json([{ host_id: 1, ip_address: '192.0.2.1', hostname: null, rtt: 1, mac: null, discovery_method: 'SNMP' }]);
  await assert.rejects(getNetworkScanHosts(3));
});

test('validates discovery limits like the backend', () => {
  assert.equal(validateDiscoveryOptions({ timeout: 1, maxWorkers: 20 }), null);
  for (const options of [{ timeout: 0, maxWorkers: 20 }, { timeout: 6, maxWorkers: 20 }, { timeout: 1, maxWorkers: 51 }, { timeout: 1, maxWorkers: 2.5 }]) {
    assert.notEqual(validateDiscoveryOptions(options), null);
  }
});

test('normalizes rows without inventing missing fields and sorts by IP', () => {
  const rows = fromLiveResult([{ ip: '192.0.2.10', rtt: 2 }, { ip: '192.0.2.9', mac: 'aa:bb', rtt: null, discovery_method: 'ARP' }]);
  assert.deepEqual(rows.map((r) => r.ip), ['192.0.2.9', '192.0.2.10']);
  assert.equal(rows[1].mac, null);
  assert.equal(rows[1].hostname, null);
  assert.equal(rows[1].method, 'ICMP');
  const stored = fromScanHosts([{ host_id: 4, ip_address: '192.0.2.1', hostname: 'nas', rtt: 1, mac: null, discovery_method: 'ICMP' }]);
  assert.deepEqual(stored[0], { ip: '192.0.2.1', hostId: 4, hostname: 'nas', mac: null, vendor: null, rtt: 1, method: 'ICMP' });
});

test('parses port lists and ranges with limits', () => {
  assert.deepEqual(parsePorts('443, 22 80 22', 100), { ports: [22, 80, 443] });
  assert.deepEqual(parsePorts('8000-8003', 100), { ports: [8000, 8001, 8002, 8003] });
  for (const bad of ['', 'abc', '0', '70000', '90-80', '1-200']) assert.ok('error' in parsePorts(bad, 100), bad);
  assert.ok('error' in parsePorts('1-15,100-110', 20));
});

test('advanced discovery accepts hostname, vendor and null values', async () => {
  const item = { ip: '192.0.2.7', mac: 'aa:bb:cc:00:00:01', rtt: null, hostname: 'printer.lan', vendor: 'Acme', discovery_method: 'ARP' };
  globalThis.fetch = async () => Response.json([item, { ip: '192.0.2.8', mac: null, rtt: 3, hostname: null, vendor: null, discovery_method: 'ICMP' }]);
  const result = await runAdvancedDiscovery({ timeout: 1, maxWorkers: 20 });
  const rows = fromLiveResult(result);
  assert.deepEqual(rows[0], { ip: '192.0.2.7', hostId: null, hostname: 'printer.lan', rtt: null, mac: 'aa:bb:cc:00:00:01', vendor: 'Acme', method: 'ARP' });
  assert.equal(rows[1].vendor, null);
  assert.equal(rows[1].hostname, null);
});

test('rejects a non-string vendor', async () => {
  globalThis.fetch = async () => Response.json([{ ip: '192.0.2.7', mac: null, rtt: 1, hostname: null, vendor: 42, discovery_method: 'ICMP' }]);
  await assert.rejects(runAdvancedDiscovery({ timeout: 1, maxWorkers: 20 }));
});

test('adds vendors from the last run to stored rows only where known', () => {
  const stored = fromScanHosts([
    { host_id: 1, ip_address: '192.0.2.7', hostname: null, rtt: 1, mac: 'aa', discovery_method: 'ARP' },
    { host_id: 2, ip_address: '192.0.2.8', hostname: null, rtt: 1, mac: null, discovery_method: 'ICMP' },
  ]);
  const live = fromLiveResult([{ ip: '192.0.2.7', mac: 'aa', rtt: 1, hostname: null, vendor: 'Acme', discovery_method: 'ARP' }]);
  assert.deepEqual(withVendors(stored, live).map((r) => r.vendor), ['Acme', null]);
  assert.equal(withVendors(stored, []), stored);
});
