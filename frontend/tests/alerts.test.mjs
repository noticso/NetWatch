import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { acknowledgeAlert, getAlertHistory } from '../api/alerts.ts';
import { ApiError } from '../api/client.ts';
import { filterActiveAlerts, formatDuration, severityBadge, summarizeAlerts } from '../utils/alerts.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });

const alert = (id, severity, acknowledged_at = null) => ({ id, host_id: 1, alert_type: 'HIGH_LATENCY', severity, triggered_at: '2026-12-11T10:00:00Z', acknowledged_at });
const alerts = [alert(1, 'CRITICAL'), alert(2, 'WARNING', '2026-12-11T10:01:00Z'), alert(3, 'WARNING')];

test('acknowledges with one POST and validates the confirmation', async () => {
  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/backend-api/alerts/7/acknowledge');
    assert.equal(options.method, 'POST');
    return Response.json({ status: 'acknowledged', alert_id: 7, acknowledged_at: '2026-12-11T10:00:00Z' });
  };
  assert.equal((await acknowledgeAlert(7)).alert_id, 7);
  globalThis.fetch = async () => Response.json({ alert_id: 8, acknowledged_at: '2026-12-11T10:00:00Z' });
  await assert.rejects(acknowledgeAlert(7));
});

test('surfaces 404 for already acknowledged or resolved alerts', async () => {
  globalThis.fetch = async () => Response.json({ detail: 'No acknowledgeable alert found' }, { status: 404 });
  await assert.rejects(acknowledgeAlert(7), (error) => error instanceof ApiError && error.status === 404);
  await assert.rejects(acknowledgeAlert(0), /Invalid alert ID/);
});

test('requests alert history per host with a limit', async () => {
  globalThis.fetch = async (url) => {
    assert.equal(url, '/backend-api/alerts/history?host_id=4&limit=100');
    return Response.json([{ ...alert(1, 'WARNING'), resolved_at: '2026-12-11T11:00:00Z' }]);
  };
  assert.equal((await getAlertHistory(4)).length, 1);
});

test('filters and summarizes active alerts', () => {
  assert.deepEqual(summarizeAlerts(alerts), { total: 3, critical: 1, warning: 2, unacknowledged: 2 });
  assert.deepEqual(filterActiveAlerts(alerts, { severity: 'WARNING', acknowledged: 'no' }).map((a) => a.id), [3]);
  assert.deepEqual(filterActiveAlerts(alerts, { severity: 'all', acknowledged: 'yes' }).map((a) => a.id), [2]);
});

test('labels severities and durations', () => {
  assert.equal(severityBadge('CRITICAL').tone, 'critical');
  assert.equal(severityBadge('WARNING').tone, 'warning');
  assert.equal(severityBadge('INFO').label, 'INFO');
  assert.equal(formatDuration('2026-12-11T10:00:00Z', '2026-12-11T10:00:30Z'), '30 s');
  assert.equal(formatDuration('2026-12-11T10:00:00Z', '2026-12-11T12:05:00Z'), '2 h 5 min');
});
