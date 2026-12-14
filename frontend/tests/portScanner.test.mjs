import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { runTCPScan, validateScanTimeout } from '../api/tcp.ts';
import { countByStatus, portStatusDisplay, serviceDisplay } from '../utils/portStatus.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });

test('posts the scan request to the backend', async () => {
  const response = { host: '192.0.2.1', ports: [{ port: 22, status: 'open', service: 'ssh', banner: 'SSH-2.0' }, { port: 81, status: 'closed', service: null, banner: null }] };
  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/backend-api/tcp/scan');
    assert.equal(options.method, 'POST');
    assert.deepEqual(JSON.parse(options.body), { host: '192.0.2.1', ports: [22, 81], timeout: 2 });
    return Response.json(response);
  };
  assert.deepEqual(await runTCPScan('192.0.2.1', [22, 81], 2), response);
});

test('validates input before contacting the backend', async () => {
  globalThis.fetch = async () => assert.fail('Unexpected request');
  await assert.rejects(runTCPScan('192.0.2.1', [], 2), /between 1 and 100/);
  await assert.rejects(runTCPScan('192.0.2.1', Array.from({ length: 101 }, (_, i) => i + 1), 2), /between 1 and 100/);
  await assert.rejects(runTCPScan('192.0.2.1; ls', [22], 2), /valid hostname/);
  await assert.rejects(runTCPScan('192.0.2.1', [22], 0), /Timeout/);
  assert.equal(validateScanTimeout(5), null);
});

test('rejects malformed scan responses', async () => {
  globalThis.fetch = async () => Response.json({ host: 'x', ports: [{ port: 22 }] });
  await assert.rejects(runTCPScan('192.0.2.1', [22], 2));
});

test('distinguishes open, closed and unanswered ports without guessing', () => {
  assert.equal(portStatusDisplay('open').label, 'Open');
  assert.equal(portStatusDisplay('closed').label, 'Closed');
  assert.equal(portStatusDisplay('timeout').label, 'No response');
  assert.equal(portStatusDisplay('weird').label, 'weird');
  assert.equal(portStatusDisplay('unknown').label, 'Not verifiable');
  assert.deepEqual(countByStatus([{ status: 'open' }, { status: 'timeout' }, { status: 'TIMEOUT' }, { status: 'unknown' }, { status: 'x' }]), { open: 1, closed: 0, timeout: 2, unknown: 1, other: 1 });
  assert.deepEqual(serviceDisplay('ssh'), { label: 'ssh', known: true });
  assert.deepEqual(serviceDisplay('unknown'), { label: 'Unknown', known: false });
  assert.deepEqual(serviceDisplay(null), { label: '—', known: false });
});

test('stored TCP results carry the backend service name, null when not open', async (t) => {
  const { getTCPScanResults } = await import('../api/history.ts');
  const rows = [
    { id: 1, tcp_scan_id: 3, port: 22, status: 'open', banner: 'SSH-2.0', service: 'ssh' },
    { id: 2, tcp_scan_id: 3, port: 9999, status: 'open', banner: null, service: 'unknown' },
    { id: 3, tcp_scan_id: 3, port: 81, status: 'closed', banner: null, service: null },
  ];
  t.mock.method(globalThis, 'fetch', async () => Response.json(rows));
  assert.deepEqual((await getTCPScanResults(3)).map((r) => r.service), ['ssh', 'unknown', null]);
  t.mock.method(globalThis, 'fetch', async () => Response.json([{ ...rows[0], service: 1 }]));
  await assert.rejects(getTCPScanResults(3));
});
