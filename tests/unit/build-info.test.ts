import assert from 'node:assert/strict';
import test from 'node:test';
import { createBuildInfo, formatBuildTime, resolveCommit } from '../../src/lib/build-info';

test('build time is shown in Vietnam time, 24-hour', () => {
  // 2026-12-09 03:42 UTC is 10:42 in Hồ Chí Minh City.
  assert.equal(formatBuildTime(new Date('2026-12-09T03:42:10Z')), '09/12/2026 10:42 (GMT+7)');
  // Crosses midnight into the next local day.
  assert.equal(formatBuildTime(new Date('2026-12-31T17:05:00Z')), '01/01/2027 00:05 (GMT+7)');
});

test('commit comes from CI first, then git, else none', () => {
  const sha = '3bfc9af51a2b3c4d5e6f708192a3b4c5d6e7f809';
  assert.equal(resolveCommit({ GITHUB_SHA: sha }, () => 'ffffffff'), '3bfc9af');
  assert.equal(resolveCommit({}, () => `${sha}\n`), '3bfc9af');
  assert.equal(resolveCommit({ GITHUB_SHA: 'not-a-sha' }, () => { throw new Error('no git'); }), null);
});

test('one stamp carries the instant, its label and the commit', () => {
  const info = createBuildInfo(new Date('2026-12-09T03:42:10Z'), 'abc1234');
  assert.deepEqual(info, { iso: '2026-12-09T03:42:10.000Z', label: '09/12/2026 10:42 (GMT+7)', commit: 'abc1234' });
});
