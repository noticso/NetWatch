import assert from 'node:assert/strict';
import { test } from 'node:test';
import { ApiError } from '../api/client.ts';
import { describeError } from '../utils/errors.ts';

test('explains why a request failed', () => {
  assert.equal(describeError(new ApiError(502, 'Bad Gateway'), 'Request failed'), 'Request failed: the backend is not reachable.');
  assert.equal(describeError(new ApiError(404, 'Not Found', 'Host not found'), 'Request failed'), 'Request failed: Host not found');
  assert.equal(describeError(new ApiError(500, 'Server Error'), 'Request failed'), 'Request failed (HTTP 500).');
  assert.equal(describeError(new TypeError('fetch failed'), 'Request failed'), 'Request failed: the backend is not reachable.');
  assert.equal(describeError(new DOMException('t', 'TimeoutError'), 'Request failed'), 'Request failed: the backend did not answer in time.');
});

test('uses one message when the backend cannot use a target', () => {
  const expected = 'Scan failed: the target could not be resolved or its address is not allowed.';
  for (const [status, detail] of [[422, 'Unable to resolve hostname'], [422, 'Unable to resolve an allowed target'], [400, "IP Address can't be None"]]) {
    assert.equal(describeError(new ApiError(status, 'x', detail), 'Scan failed'), expected);
  }
});
