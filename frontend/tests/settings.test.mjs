import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { DEFAULT_ALERT_CONFIG, getAlertConfig, updateAlertConfig, validateAlertConfig } from '../api/alerts.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });

test('loads and saves the configuration with PUT', async () => {
  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/backend-api/alerts/config');
    assert.equal(options.method, undefined);
    return Response.json(DEFAULT_ALERT_CONFIG);
  };
  assert.deepEqual(await getAlertConfig(), DEFAULT_ALERT_CONFIG);
  const next = { ...DEFAULT_ALERT_CONFIG, latency_threshold: 250 };
  globalThis.fetch = async (url, options) => {
    assert.equal(options.method, 'PUT');
    assert.deepEqual(JSON.parse(options.body), next);
    return Response.json(next);
  };
  assert.deepEqual(await updateAlertConfig(next), next);
});

test('validates like the backend schema', () => {
  assert.deepEqual(validateAlertConfig(DEFAULT_ALERT_CONFIG), {});
  const errors = validateAlertConfig({ latency_threshold: 0, packet_loss_threshold: 101, failure_threshold: 1.5, recovery_threshold: 0 });
  assert.deepEqual(Object.keys(errors).sort(), ['failure_threshold', 'latency_threshold', 'packet_loss_threshold', 'recovery_threshold']);
  assert.equal(Object.keys(validateAlertConfig({ ...DEFAULT_ALERT_CONFIG, packet_loss_threshold: 100 })).length, 0);
  assert.ok(validateAlertConfig({ ...DEFAULT_ALERT_CONFIG, latency_threshold: Number.NaN }).latency_threshold);
});

test('never sends an invalid configuration', async () => {
  globalThis.fetch = async () => assert.fail('Unexpected request');
  await assert.rejects(updateAlertConfig({ ...DEFAULT_ALERT_CONFIG, failure_threshold: 0 }));
});

test('surfaces backend validation details', async () => {
  globalThis.fetch = async () => Response.json({ detail: [{ msg: 'Input should be greater than 0' }] }, { status: 422 });
  await assert.rejects(updateAlertConfig(DEFAULT_ALERT_CONFIG), (error) => error.detail === 'Input should be greater than 0');
});
