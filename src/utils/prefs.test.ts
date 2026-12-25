import { test } from 'node:test';
import assert from 'node:assert/strict';
import { DEFAULT_PREFS, loadPrefs, sanitizePrefs, savePrefs, STORAGE_PREFS_KEY, toProtect, toSlider } from './prefs';

test('first start: smoothing 90 %, song 100 %, metronome on at 65 %, speed 1x', () => {
  assert.deepEqual(sanitizePrefs(null), { smoothing: 90, songVolume: 1, clickVolume: 0.65, clickOn: true, speed: 1 });
  assert.deepEqual([toProtect(90), toSlider(0.95)], [0.95, 90]);
});
test('unusable stored values fall back one by one', () => {
  const raw = { smoothing: 0, songVolume: 7, clickVolume: '0.3', clickOn: false, speed: 3, x: 1 };
  assert.deepEqual(sanitizePrefs(raw), { smoothing: 0, songVolume: 1, clickVolume: 0.65, clickOn: false, speed: 1 });
});
test('stored and read again; without localStorage the defaults', () => {
  const store = new Map<string, string>();
  const use = (value: unknown) => Object.defineProperty(globalThis, 'localStorage', { value, configurable: true });
  use({ getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => store.set(k, v) });
  const mine = { smoothing: 0, songVolume: 0.4, clickVolume: 0.2, clickOn: false, speed: 0.75 as const };
  savePrefs(mine);
  assert.deepEqual(loadPrefs(), mine);
  store.set(STORAGE_PREFS_KEY, '{broken');
  assert.deepEqual(loadPrefs(), DEFAULT_PREFS);
  use(undefined);   // blocked by the browser
  savePrefs(mine);
  assert.deepEqual(loadPrefs(), DEFAULT_PREFS);
});
