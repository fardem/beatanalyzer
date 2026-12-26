import { beforeEach, test } from 'node:test';
import assert from 'node:assert/strict';
import { findWork, MAX_WORKS, putWork, removeWork, SavedWork, songIdOf } from './savedWork';

const KEY = 'beatanalyzer.work';
let store: Map<string, string>;
let limit = Infinity;
const use = (value: unknown) => Object.defineProperty(globalThis, 'localStorage', { value, configurable: true });

beforeEach(() => {
  store = new Map();
  limit = Infinity;
  use({
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => {
      if (v.length > limit) throw new DOMException('full', 'QuotaExceededError');
      store.set(k, v);
    },
  });
});

const work = (id: number, more: Partial<SavedWork> = {}): SavedWork => ({
  id, song: 'A', engine: 'beat_this', savedAt: id, smooth: true, protect: 0.95,
  ops: [{ kind: 'downbeat', dir: 1 }], cues: [{ time: 2, downbeat: false }], ...more,
});
const find = (...a: Parameters<typeof findWork>) => findWork(...a)?.id ?? null;

test('a song is known by its content, not by its name', async () => {
  const id = await songIdOf(new Uint8Array([1, 2, 3]).buffer);
  assert.equal(id, '039058c6f2c0cb492c533b0a4d14ef77cc0f78abccced5287d84a1a2011cfb81');
  assert.notEqual(await songIdOf(new Uint8Array([1, 2, 4]).buffer), id);
});

test('the newest work of this song comes back, with everything in it', () => {
  const second = work(2, { smooth: false, cues: [{ time: 4, downbeat: false }] });
  for (const w of [work(1), second, work(3, { song: 'B' })]) putWork(w);
  assert.deepEqual(findWork('A', 'beat_this'), second);
  assert.equal(findWork('C', 'beat_this'), null);
});

test('one entry per visit: saving again replaces it, without corrections and cues it goes', () => {
  putWork(work(1));
  putWork(work(2));
  putWork(work(2, { cues: [] }));
  assert.deepEqual(findWork('A', 'beat_this')?.cues, []);
  putWork(work(2, { ops: [], cues: [] }));
  assert.equal(find('A', 'beat_this'), 1);
  removeWork(1);
  assert.equal(find('A', 'beat_this'), null);
});

test('work of the same engine first, else that of a model, never that of librosa or the browser', () => {
  putWork(work(1, { engine: 'browser' }));
  assert.equal(find('A', 'beat_this'), null);
  putWork(work(2));
  putWork(work(3, { engine: 'md_beat_this' }));
  assert.deepEqual([find('A', 'beat_this'), find('A', 'librosa'), find('A', 'browser')], [2, 3, 1]);
  assert.equal(find('A', 'beat_this', 2), 3);
});

test('limits: the oldest entries go, also when the browser storage is full', () => {
  for (let i = 1; i <= MAX_WORKS + 1; i++) putWork(work(i, { song: `S${i}` }));
  assert.deepEqual([find('S1', 'beat_this'), find('S2', 'beat_this')], [null, 2]);
  store.clear();
  limit = JSON.stringify([work(1), work(2)]).length + 2;   // room for two
  for (let i = 1; i <= 3; i++) putWork(work(i, { song: `S${i}` }));
  assert.deepEqual(['S1', 'S2', 'S3'].map((s) => find(s, 'beat_this')), [null, 2, 3]);
  putWork(work(4, { song: 'S4', ops: Array(1000).fill({ kind: 'insert', time: 1 }) }));   // too large even alone
  assert.equal(find('S3', 'beat_this'), 3);
});

test('broken entries and a blocked storage do no harm', () => {
  store.set(KEY, JSON.stringify([{ id: 1, song: 'A' }, null, work(2)]));
  assert.equal(find('A', 'beat_this'), 2);
  store.set(KEY, '{');
  assert.equal(find('A', 'beat_this'), null);
  const blocked = () => { throw new Error('blocked'); };
  use({ getItem: blocked, setItem: blocked });
  putWork(work(1));
  assert.equal(find('A', 'beat_this'), null);
});
