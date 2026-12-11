import assert from 'node:assert/strict';
import { test } from 'node:test';
import { deriveHostStatus } from '../utils/hostStatus.ts';
import { filterAndSortHosts } from '../utils/hostFilters.ts';
import { mapWithConcurrency } from '../utils/concurrency.ts';
import { formatMs, formatPercent, formatRelative } from '../utils/format.ts';

const measurement = (received, extra = {}) => ({ id: 1, host_id: 1, timestamp: '2026-12-11T10:00:00Z', packets_sent: 4, packets_received: received, packets_lost: 4 - received, packet_loss: (4 - received) * 25, rtt_min: 1, rtt_max: 3, rtt_avg: 2, ...extra });
const alert = (severity) => ({ id: 1, host_id: 1, alert_type: 'X', severity, triggered_at: '2026-12-11T10:00:00Z', acknowledged_at: null });

test('derives host status from backend alerts first, then the latest measurement', () => {
  assert.equal(deriveHostStatus([alert('WARNING'), alert('CRITICAL')], measurement(4)), 'critical');
  assert.equal(deriveHostStatus([alert('WARNING')], measurement(4)), 'warning');
  assert.equal(deriveHostStatus([], measurement(1)), 'online');
  assert.equal(deriveHostStatus([], measurement(0)), 'offline');
  assert.equal(deriveHostStatus([], null), 'unknown');
});

const item = (id, ip, hostname, status, latest) => ({ host: { id, ip_address: ip, hostname }, status, alerts: [], latest });
const items = [
  item(1, '192.168.1.10', 'nas', 'online', measurement(4, { rtt_avg: 5 })),
  item(2, '192.168.1.2', null, 'unknown', null),
  item(3, '10.0.0.1', 'Router', 'offline', measurement(0, { rtt_avg: null })),
];

test('sorts IP addresses numerically, not alphabetically', () => {
  const ips = filterAndSortHosts(items, { search: '', status: 'all', sort: 'ip', direction: 'asc' }).map((i) => i.host.ip_address);
  assert.deepEqual(ips, ['10.0.0.1', '192.168.1.2', '192.168.1.10']);
});

test('keeps hosts without a value last in both directions', () => {
  for (const direction of ['asc', 'desc']) {
    const sorted = filterAndSortHosts(items, { search: '', status: 'all', sort: 'latency', direction });
    assert.equal(sorted[0].host.id, 1);
  }
});

test('filters by status and case-insensitive search on IP or hostname', () => {
  assert.deepEqual(filterAndSortHosts(items, { search: 'ROUT', status: 'all', sort: 'ip', direction: 'asc' }).map((i) => i.host.id), [3]);
  assert.deepEqual(filterAndSortHosts(items, { search: '192.168', status: 'online', sort: 'ip', direction: 'asc' }).map((i) => i.host.id), [1]);
});

test('limits concurrent work and preserves order', async () => {
  let running = 0; let peak = 0;
  const result = await mapWithConcurrency([1, 2, 3, 4, 5], 2, async (n) => {
    running++; peak = Math.max(peak, running);
    await new Promise((r) => setTimeout(r, 5));
    running--; return n * 10;
  });
  assert.deepEqual(result, [10, 20, 30, 40, 50]);
  assert.equal(peak, 2);
});

test('formats missing values as a dash instead of inventing numbers', () => {
  assert.equal(formatMs(null), '—');
  assert.equal(formatMs(2.345), '2.35 ms');
  assert.equal(formatPercent(25), '25%');
  assert.equal(formatRelative('2026-12-11T10:00:00Z', Date.parse('2026-12-11T10:05:00Z')), '5 min ago');
});
