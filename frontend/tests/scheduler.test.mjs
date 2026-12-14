import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import {
  createMonitoringJob, deleteMonitoringJob, getMonitoringJobs, isJob, pauseMonitoringJob,
  resumeMonitoringJob, updateMonitoringJobInterval, upsertJob,
} from '../api/scheduler.ts';
import { jobLabel, jobStatusDisplay, jobsByHost, sortJobs } from '../utils/jobs.ts';
import { formatInterval } from '../utils/format.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });

const job = (overrides = {}) => ({
  id: 'monitoring_192.0.2.10', host_id: 1, ip_address: '192.0.2.10', hostname: null, interval: 60,
  paused: false, last_run_time: null, next_run_time: '2026-12-14T20:01:00+00:00', ...overrides,
});

function expectRequest(method, url, body, response) {
  globalThis.fetch = async (actualUrl, options) => {
    assert.equal(actualUrl, url);
    assert.equal(options.method, method);
    if (body === undefined) assert.equal(options.body, undefined);
    else assert.deepEqual(JSON.parse(options.body), body);
    return Response.json(response);
  };
}

test('uses the IP-addressed scheduler endpoints', async () => {
  expectRequest(undefined, '/backend-api/scheduler/jobs', undefined, [job()]);
  assert.deepEqual(await getMonitoringJobs(), [job()]);
  expectRequest('POST', '/backend-api/scheduler/jobs', { hostname: 'nas.local', interval: 60 }, job({ hostname: 'nas.local' }));
  assert.equal((await createMonitoringJob(' nas.local ', 60)).ip_address, '192.0.2.10');
  expectRequest('PATCH', '/backend-api/scheduler/jobs/192.0.2.10', { interval: 120 }, job({ interval: 120, paused: true }));
  assert.equal((await updateMonitoringJobInterval('192.0.2.10', 120)).paused, true);
  expectRequest('POST', '/backend-api/scheduler/jobs/192.0.2.10/pause', undefined, job({ paused: true }));
  assert.equal((await pauseMonitoringJob('192.0.2.10')).paused, true);
  expectRequest('POST', '/backend-api/scheduler/jobs/192.0.2.10/resume', undefined, job());
  assert.equal((await resumeMonitoringJob('192.0.2.10')).paused, false);
  expectRequest('DELETE', '/backend-api/scheduler/jobs/192.0.2.10', undefined, { status: 'removed', ip_address: '192.0.2.10' });
  await deleteMonitoringJob('192.0.2.10');
});

test('validates the job contract, including nullable fields', () => {
  assert.equal(isJob(job()), true);
  assert.equal(isJob(job({ hostname: 'nas', last_run_time: '2026-12-14T20:00:00+00:00', next_run_time: null })), true);
  for (const bad of [job({ paused: 'no' }), job({ host_id: 0 }), job({ ip_address: undefined }), job({ last_run_time: 'yesterday' }),
    { id: 'monitoring_x', hostname: 'x', interval: 60, next_run_time: null }]) assert.equal(isJob(bad), false);
});

test('rejects invalid intervals before any request', async () => {
  globalThis.fetch = async () => assert.fail('Unexpected request');
  await assert.rejects(updateMonitoringJobInterval('192.0.2.10', 9), /between 10 and 86400/);
  await assert.rejects(createMonitoringJob('192.0.2.10', 86401), /between 10 and 86400/);
});

test('surfaces backend errors such as an unknown job', async () => {
  globalThis.fetch = async () => Response.json({ detail: 'Monitoring job not found' }, { status: 404 });
  await assert.rejects(pauseMonitoringJob('192.0.2.99'), (error) => error.status === 404 && error.detail === 'Monitoring job not found');
});

test('keeps one row per IP and derives display from the backend fields', () => {
  const list = [job(), job({ id: 'monitoring_192.0.2.11', host_id: 2, ip_address: '192.0.2.11', hostname: 'alpha' })];
  const replaced = upsertJob(list, job({ interval: 300 }));
  assert.equal(replaced.length, 2);
  assert.equal(replaced[0].interval, 300);
  assert.equal(upsertJob(list, job({ ip_address: '192.0.2.12', host_id: 3 })).length, 3);
  assert.deepEqual(jobStatusDisplay(job({ paused: true, next_run_time: '2026-12-14T20:01:00+00:00' })).label, 'Paused');
  assert.deepEqual(jobStatusDisplay(job({ next_run_time: null })).label, 'Active');
  assert.equal(jobLabel(job()), '192.0.2.10');
  assert.equal(jobLabel(job({ hostname: 'nas' })), 'nas');
  assert.deepEqual(sortJobs(list).map(jobLabel), ['192.0.2.10', 'alpha']);
  assert.equal(jobsByHost(list).get(2).hostname, 'alpha');
  assert.deepEqual([45, 120, 7200].map(formatInterval), ['45 s', '2 min', '2 h']);
});
