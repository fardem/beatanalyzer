import { test } from 'node:test';
import assert from 'node:assert/strict';
import { updateNotice } from './updateNotice';

const keys = (...a: Parameters<typeof updateNotice>) => updateNotice(...a).map(([key, params]) => [key, params?.version ?? null]);

test('restart: as long as the running server is older than the installed files', () => {
  assert.deepEqual(keys('0.7.1', '0.7.0'), [['web.update.restart', '0.7.1']]);   // also after reloading the page
  assert.deepEqual(keys('0.7.1', '0.7.1'), []);
  assert.deepEqual(keys(undefined, '0.7.0'), []);                                // no answer from one of them
  assert.deepEqual(keys('0.7.1', undefined), []);
});

test('after an update: packages that failed are named, nothing new is said', () => {
  assert.deepEqual(keys('0.7.1', '0.7.0', { updated: true, version: '0.7.1', packages: false }),
    [['web.update.restart', '0.7.1'], ['web.update.packages', null]]);
  assert.deepEqual(keys('0.7.1', '0.7.0', { updated: true, version: '0.7.1', packages: true }), [['web.update.restart', '0.7.1']]);
  assert.deepEqual(keys('0.7.1', '0.7.1', { updated: false, version: '0.7.1' }), [['web.update.current', '0.7.1']]);
});
