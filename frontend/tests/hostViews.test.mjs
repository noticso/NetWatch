import assert from 'node:assert/strict';
import { test } from 'node:test';
import { filterAndSortHosts } from '../utils/hostFilters.ts';
import { getHostOverviews, joinLatest } from '../api/hostOverview.ts';
import { formatMs, formatPercent, formatRelative } from '../utils/format.ts';

const measurement = (received, extra = {}) => ({ id: 1, host_id: 1, timestamp: '2026-12-11T10:00:00Z', packets_sent: 4, packets_received: received, packets_lost: 4 - received, packet_loss: (4 - received) * 25, rtt_min: 1, rtt_max: 3, rtt_avg: 2, ...extra });

const item = (id, ip, hostname, reachability, latest, severity = null) => ({ host: { id, ip_address: ip, hostname, reachability, severity }, latest });
const items = [
  item(1, '192.168.1.10', 'nas', 'ONLINE', measurement(4, { rtt_avg: 5 })),
  item(2, '192.168.1.2', null, 'UNKNOWN', null),
  item(3, '10.0.0.1', 'Router', 'OFFLINE', measurement(0, { rtt_avg: null }), 'CRITICAL'),
];

test('sorts IP addresses numerically, not alphabetically', () => {
  const ips = filterAndSortHosts(items, { search: '', reachability: 'all', severity: 'all', sort: 'ip', direction: 'asc' }).map((i) => i.host.ip_address);
  assert.deepEqual(ips, ['10.0.0.1', '192.168.1.2', '192.168.1.10']);
});

test('keeps hosts without a value last in both directions', () => {
  for (const direction of ['asc', 'desc']) {
    const sorted = filterAndSortHosts(items, { search: '', reachability: 'all', severity: 'all', sort: 'latency', direction });
    assert.equal(sorted[0].host.id, 1);
  }
});

test('filters by status and case-insensitive search on IP or hostname', () => {
  assert.deepEqual(filterAndSortHosts(items, { search: 'ROUT', reachability: 'all', severity: 'all', sort: 'ip', direction: 'asc' }).map((i) => i.host.id), [3]);
  assert.deepEqual(filterAndSortHosts(items, { search: '192.168', reachability: 'ONLINE', severity: 'all', sort: 'ip', direction: 'asc' }).map((i) => i.host.id), [1]);
  assert.deepEqual(filterAndSortHosts(items, { search: '', reachability: 'all', severity: 'CRITICAL', sort: 'ip', direction: 'asc' }).map((i) => i.host.id), [3]);
  assert.deepEqual(filterAndSortHosts(items, { search: '', reachability: 'all', severity: 'none', sort: 'ip', direction: 'asc' }).map((i) => i.host.id), [2, 1]);
});

const summary = (host_id, extra = {}) => ({ host_id, ip_address: `192.0.2.${host_id}`, timestamp: null, rtt_min: null, rtt_max: null, rtt_avg: null, packet_loss: null, ...extra });
const host = (id) => ({ id, ip_address: `192.0.2.${id}`, hostname: null, reachability: 'UNKNOWN', severity: null });

test('joins the latest ICMP summary by host_id, keeping null apart from zero', () => {
  const rows = joinLatest([host(1), host(2), host(3), host(4)], [
    summary(3, { timestamp: '2026-12-11T10:00:00Z', rtt_min: 0, rtt_max: 0, rtt_avg: 0, packet_loss: 0 }),
    summary(2, { timestamp: '2026-12-11T10:00:00Z', packet_loss: 100 }),
    summary(1),
  ]);
  assert.equal(rows[0].latest, null); // never measured
  assert.deepEqual(rows[1].latest, { timestamp: '2026-12-11T10:00:00Z', packet_loss: 100, rtt_avg: null }); // unreachable
  assert.deepEqual(rows[2].latest, { timestamp: '2026-12-11T10:00:00Z', packet_loss: 0, rtt_avg: 0 }); // real zeros
  assert.equal(rows[3].latest, null); // missing from the summary
});

test('loads host overviews with two requests instead of one per host', async (t) => {
  const urls = [];
  t.mock.method(globalThis, 'fetch', async (url) => {
    urls.push(url);
    return Response.json(url.includes('/history/icmp/latest') ? [summary(1, { timestamp: '2026-12-11T10:00:00Z', rtt_avg: 2, packet_loss: 0 })] : [host(1), host(2)]);
  });
  const rows = await getHostOverviews();
  assert.deepEqual(urls.sort(), ['/backend-api/history/icmp/latest', '/backend-api/hosts']);
  assert.equal(rows[0].latest.rtt_avg, 2);
  assert.equal(rows[1].latest, null);
});

test('rejects a malformed latest summary', async (t) => {
  t.mock.method(globalThis, 'fetch', async (url) => Response.json(url.includes('/latest') ? [summary(1, { packet_loss: '0' })] : [host(1)]));
  await assert.rejects(getHostOverviews());
});

test('formats missing values as a dash instead of inventing numbers', () => {
  assert.equal(formatMs(null), '—');
  assert.equal(formatMs(2.345), '2.35 ms');
  assert.equal(formatPercent(25), '25%');
  assert.equal(formatRelative('2026-12-11T10:00:00Z', Date.parse('2026-12-11T10:05:00Z')), '5 min ago');
});
