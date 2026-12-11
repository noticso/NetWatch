import assert from 'node:assert/strict';
import { test } from 'node:test';
import { countHosts, networkStats, recentAlerts } from '../utils/overview.ts';

const row = (id, reachability, latest) => ({ host: { id, ip_address: `192.0.2.${id}`, hostname: null, reachability, severity: null }, latest });
const m = (packet_loss, rtt_avg) => ({ timestamp: '2026-12-11T10:00:00Z', packets_received: rtt_avg === null ? 0 : 4, packet_loss, rtt_avg });

test('counts hosts by backend reachability', () => {
  assert.deepEqual(countHosts([row(1, 'ONLINE', null), row(2, 'OFFLINE', null), row(3, 'UNKNOWN', null), row(4, 'ONLINE', null)]),
    { total: 4, online: 2, offline: 1, unknown: 1 });
});

test('reports unavailable statistics as null, never zero', () => {
  assert.deepEqual(networkStats([]), { measuredHosts: 0, avgLatency: null, avgPacketLoss: null });
  assert.deepEqual(networkStats([row(1, 'UNKNOWN', null)]), { measuredHosts: 0, avgLatency: null, avgPacketLoss: null });
  // An unreachable host contributes packet loss but no latency.
  assert.deepEqual(networkStats([row(1, 'OFFLINE', m(100, null))]), { measuredHosts: 1, avgLatency: null, avgPacketLoss: 100 });
});

test('averages the latest measurement of measured hosts only', () => {
  const stats = networkStats([row(1, 'ONLINE', m(0, 10)), row(2, 'ONLINE', m(50, 30)), row(3, 'OFFLINE', m(100, null)), row(4, 'UNKNOWN', null)]);
  assert.equal(stats.measuredHosts, 3);
  assert.equal(stats.avgLatency, 20);
  assert.equal(stats.avgPacketLoss, 50);
});

test('lists the most recent alerts first', () => {
  const alert = (id, triggered_at) => ({ id, host_id: 1, alert_type: 'X', severity: 'WARNING', triggered_at, acknowledged_at: null });
  const list = [alert(1, '2026-12-11T08:00:00Z'), alert(2, '2026-12-11T10:00:00Z'), alert(3, '2026-12-11T09:00:00Z')];
  assert.deepEqual(recentAlerts(list, 2).map((a) => a.id), [2, 3]);
});
