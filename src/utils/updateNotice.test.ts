import { test } from 'node:test';
import assert from 'node:assert/strict';
import { updateNotice } from './updateNotice';

test('restart: as long as the running server is older than the installed files', () => {
  assert.deepEqual(updateNotice({ current: '0.7.1' }, '0.7.0'), ['web.update.restart', { version: '0.7.1' }]);
  assert.equal(updateNotice({ current: '0.7.1' }, '0.7.1'), null);
  assert.equal(updateNotice(null, '0.7.0'), null);          // no answer from one of them
  assert.equal(updateNotice({ current: '0.7.1' }), null);
});

test('packages that failed: one instruction, the one that installs them', () => {
  assert.deepEqual(updateNotice({ current: '0.7.1', packages: false }, '0.7.0'), ['web.update.packages', { version: '0.7.1' }]);
  assert.deepEqual(updateNotice({ current: '0.7.1', packages: true }, '0.7.0'), ['web.update.restart', { version: '0.7.1' }]);
});

test('update clicked, but there was nothing new', () => {
  assert.deepEqual(updateNotice({ current: '0.7.1' }, '0.7.1', true), ['web.update.current', { version: '0.7.1' }]);
});
