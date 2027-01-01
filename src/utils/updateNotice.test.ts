import { test } from 'node:test';
import assert from 'node:assert/strict';
import { updateNotice } from './updateNotice';

test('restart: as long as the running server is older than the installed files', () => {
  assert.equal(updateNotice('0.7.1', '0.7.0', false), 'web.update.restart');
  assert.equal(updateNotice('0.7.1', '0.7.1', false), null);
  assert.equal(updateNotice(undefined, '0.7.0', false), null);   // no answer from one of them
  assert.equal(updateNotice('0.7.1', undefined, false), null);
});

test('update clicked, but there was nothing new', () => {
  assert.equal(updateNotice('0.7.1', '0.7.1', true), 'web.update.current');
  assert.equal(updateNotice('0.7.1', '0.7.0', true), 'web.update.restart');   // another tab was faster
});
