import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { parseLiveEvent } from '../api/liveEvents.ts';
import { applyICMPUpdate, appendMeasurement, toMeasurement } from '../utils/liveUpdates.ts';
import { mergeHostStatus } from '../api/hostOverview.ts';
import { validateInterval, validateTarget } from '../utils/validation.ts';
import { createMonitoringJob, deleteMonitoringJob, getMonitoringJobs } from '../api/scheduler.ts';
import { runICMPCheck } from '../api/monitoring.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });

const stats = { packets_sent: 4, packets_received: 4, packets_lost: 0, packet_loss: 0, rtt_min: 1, rtt_max: 3, rtt_avg: 2 };
const update = (timestamp, host_id = 1, statistics = stats) => ({ host_id, hostname: '192.0.2.1', ip_address: '192.0.2.1', timestamp, statistics });

test('parses ICMP and alert events and ignores malformed or other messages', () => {
  const icmp = parseLiveEvent(JSON.stringify({ event: 'ICMP_UPDATE', data: update('2026-12-11T10:00:00Z') }));
  assert.equal(icmp.event, 'ICMP_UPDATE');
  assert.equal(icmp.data.statistics.rtt_avg, 2);
  const alertEvent = parseLiveEvent(JSON.stringify({ event: 'ALERT_UPDATE', data: { ...update('2026-12-11T10:00:00Z'), alerts: [{}] } }));
  assert.equal(alertEvent.event, 'ALERT_UPDATE');
  for (const raw of ['not json', JSON.stringify({ event: 'ICMP_UPDATE', data: { host_id: 1 } }),
    JSON.stringify({ event: 'NOTIFICATION_UPDATE', data: update('2026-12-11T10:00:00Z') }), 42]) {
    assert.equal(parseLiveEvent(raw), null);
  }
});

const host = (id, reachability = 'UNKNOWN', severity = 'WARNING') => ({ id, ip_address: `192.0.2.${id}`, hostname: null, reachability, severity });
const row = (latest) => ({ host: host(1), latest });

test('applies live figures but leaves backend-owned status untouched', () => {
  const next = applyICMPUpdate([row(null)], update('2026-12-11T10:00:00Z', 1, { ...stats, packets_received: 0, packet_loss: 100 }));
  assert.equal(next[0].latest.packet_loss, 100);
  assert.deepEqual(next[0].host, host(1));
});

test('merges fresh host status while keeping loaded measurements', () => {
  const latest = { timestamp: '2026-12-11T10:00:00Z', packets_received: 0, packet_loss: 100, rtt_avg: null };
  const merged = mergeHostStatus([{ host: host(1), latest }], [host(1, 'OFFLINE', 'CRITICAL')]);
  assert.deepEqual(merged, [{ host: host(1, 'OFFLINE', 'CRITICAL'), latest }]);
  assert.equal(mergeHostStatus([{ host: host(1), latest }], [host(1), host(2)]), null);
});

test('never lets an older event overwrite a newer measurement', () => {
  const items = [row({ timestamp: '2026-12-11T10:05:00Z', packets_received: 4, packet_loss: 0, rtt_avg: 1 })];
  assert.equal(applyICMPUpdate(items, update('2026-12-11T10:00:00Z')), items);
});

test('signals unknown hosts so the caller re-reads them', () => {
  assert.equal(applyICMPUpdate([row(null)], update('2026-12-11T10:00:00Z', 99)), null);
});

test('caps the live series and drops duplicates', () => {
  let series = [];
  for (let minute = 0; minute < 5; minute++) series = appendMeasurement(series, toMeasurement(update(`2026-12-11T10:0${minute}:00Z`)), 3);
  assert.equal(series.length, 3);
  assert.equal(series[0].timestamp, '2026-12-11T10:02:00Z');
  assert.equal(appendMeasurement(series, toMeasurement(update('2026-12-11T10:04:00Z')), 3), series);
});

test('validates targets and intervals like the backend', () => {
  for (const ok of ['192.168.1.1', 'router.local', 'example.com', 'nas']) assert.equal(validateTarget(ok), null);
  for (const bad of ['', '  ', '999.1.1.1', '1.2.3', 'bad host', '-x.com', 'a;rm -rf']) assert.notEqual(validateTarget(bad), null);
  assert.equal(validateInterval(60), null);
  for (const bad of [9, 86401, 1.5, Number.NaN]) assert.notEqual(validateInterval(bad), null);
});

test('scheduler client uses the real endpoints', async () => {
  const job = { id: 'monitoring_192.0.2.1', hostname: '192.0.2.1', interval: 60, next_run_time: null };
  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/backend-api/scheduler/jobs');
    assert.equal(options.method, 'POST');
    assert.deepEqual(JSON.parse(options.body), { hostname: '192.0.2.1', interval: 60 });
    return Response.json(job);
  };
  assert.deepEqual(await createMonitoringJob(' 192.0.2.1 ', 60), job);
  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/backend-api/scheduler/jobs/router.local');
    assert.equal(options.method, 'DELETE');
    return Response.json({ status: 'removed', hostname: 'router.local' });
  };
  await deleteMonitoringJob('router.local');
  globalThis.fetch = async () => Response.json([job]);
  assert.deepEqual(await getMonitoringJobs(), [job]);
});

test('rejects invalid input before contacting the backend', async () => {
  globalThis.fetch = async () => assert.fail('Unexpected request');
  await assert.rejects(createMonitoringJob('192.0.2.1', 5), /between 10 and 86400/);
  await assert.rejects(runICMPCheck('not a host'), /valid hostname/);
});

test('check now posts one ICMP request', async () => {
  let calls = 0;
  globalThis.fetch = async (url, options) => {
    calls++;
    assert.equal(url, '/backend-api/monitoring/icmp');
    assert.deepEqual(JSON.parse(options.body), { hostname: '192.0.2.1' });
    return Response.json(stats);
  };
  assert.deepEqual(await runICMPCheck('192.0.2.1'), stats);
  assert.equal(calls, 1);
});
