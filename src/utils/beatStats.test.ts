import { test } from 'node:test';
import assert from 'node:assert/strict';
import { BeatItem } from '../types/analyzer';
import { hasTempo, hasTempoDrift, intervalJitterMs, localBpms, tempoStats } from './beatStats';
import { computeTempoHistogram } from './beatEvidence';

const beats = (times: number[]): BeatItem[] =>
  times.map((time, i) => ({ id: i + 1, time, beatInBar: 1, barIndex: 1, isDownbeat: false, confidence: null, instantBpm: 120, deltaMs: 0 }));
const grid = (n: number, step: number, wobble = 0) =>
  Array.from({ length: n }, (_, i) => 0.5 + i * step + (i % 2 ? wobble : 0));

test('an even grid does not wobble', () => {
  assert.equal(intervalJitterMs(beats(grid(20, 0.5))), 0);
});

test('every 2nd beat 20 ms late: intervals swing by ±20 ms', () => {
  const j = intervalJitterMs(beats(grid(21, 0.5, 0.02)))!;
  assert.ok(Math.abs(j - 20) < 0.5, `jitter ${j}`);
});

test('a gap (missing beat) or tempo jump does not count', () => {
  const t = grid(20, 0.5);
  t.splice(10, 1);   // one interval of 1.0 s
  assert.equal(intervalJitterMs(beats(t)), 0);
});

test('too few beats: no value', () => {
  assert.equal(intervalJitterMs(beats(grid(5, 0.5))), null);
});

/** Beats of a steady song as the models give them: on a 20 ms raster. */
const raster = (bpm: number, count: number, start = 0.503) =>
  Array.from({ length: count }, (_, k) => Math.round((start + (k * 60) / bpm) * 50) / 50);
/** Beat times from the gaps between them. */
const after = (gaps: number[], start = 0.5) => {
  const times = [start];
  for (const g of gaps) times.push(Math.round((times[times.length - 1] + g) * 1000) / 1000);
  return times;
};
const rep = (gap: number, n: number) => Array<number>(n).fill(gap);

test('a steady song shows its tempo', () => {
  assert.deepEqual(tempoStats(raster(128, 100)),
    { globalBpm: 128, averageBpm: 128, medianBpm: 128, minBpm: 127.7, maxBpm: 128.6, tempoStability: 100 });
});

test('every tempo within a tenth', () => {
  for (let bpm = 70; bpm <= 180; bpm++) {
    const got = tempoStats(raster(bpm, 300)).globalBpm;
    assert.ok(Math.abs(got - bpm) <= 0.11, `${bpm} -> ${got}`);
  }
});

test('parts counted double do not move the main tempo', () => {
  const beats = after([...rep(0.52, 60), ...rep(0.26, 40)]);
  assert.equal(tempoStats(beats).globalBpm, 115.4);
  const bpms = localBpms(beats);
  assert.deepEqual([bpms[0], bpms[60], bpms[61], bpms[100]], [115.4, 115.4, 230.8, 230.8]);
});

test('half the song counted double', () => {
  assert.equal(tempoStats(after([...rep(0.26, 50), ...rep(0.52, 50)])).globalBpm, 115.4);
});

test('break and too few beats', () => {
  assert.deepEqual(localBpms(after([...rep(0.5, 10), 4, ...rep(0.5, 10)])), rep(120, 22));
  assert.deepEqual(localBpms([1]), [120]);
  for (const times of [[], [0, 3, 7]]) {
    const { globalBpm, tempoStability } = tempoStats(times);
    assert.deepEqual([globalBpm, tempoStability], [120, 100]);
  }
  assert.equal(tempoStats([1], 93).globalBpm, 93);
});

test('rounds like the server', () => {
  assert.equal(tempoStats([0, 0.384]).globalBpm, 156.3);
});

test('tempo histogram: one peak at the main tempo', () => {
  const times = raster(128, 100);
  const bpms = localBpms(times);
  const h = computeTempoHistogram(beats(times).map((b, i) => ({ ...b, instantBpm: bpms[i] })), 128);
  assert.deepEqual([h.primaryBpm, h.primarySharePct, h.secondaryBpm], [128, 100, null]);
});

test('the 20 ms steps of the models are no wobble', () => {
  for (let bpm = 70; bpm <= 180; bpm++) assert.equal(intervalJitterMs(beats(raster(bpm, 300))), 0, `${bpm} BPM`);
  assert.equal(intervalJitterMs(beats(grid(21, 0.5, 0.01))), 0);
});

const song = (times: number[]) => {
  const bpms = localBpms(times);
  return { globalBpm: tempoStats(times).globalBpm, beats: beats(times).map((b, i) => ({ ...b, instantBpm: bpms[i] })) };
};

test('no beats, one beat or only breaks give no tempo: the 120 of tempoStats is only a placeholder', () => {
  for (const times of [[], [1], [1, 9], [1, 1.05]]) assert.equal(hasTempo(beats(times)), false, String(times));
  assert.equal(hasTempo(beats([1, 9, 9.5])), true);
});

test('no drift: steady songs on the 20 ms raster, also with beats one frame off', () => {
  for (let bpm = 70; bpm <= 180; bpm++) {
    const t = raster(bpm, 300);
    assert.equal(hasTempoDrift(song(t)), false, `${bpm} BPM`);
    assert.equal(hasTempoDrift(song(t.map((v, i) => (i % 5 ? v : v + 0.02)))), false, `${bpm} BPM, every 5th beat late`);
  }
});

test('no drift: a missing beat, a double beat and a break in a steady song', () => {
  const t = raster(120, 200);
  const played = t.filter((_, i) => i !== 50 && !(i >= 100 && i <= 108));
  assert.equal(hasTempoDrift(song([...played, t[20] + 0.24].sort((a, b) => a - b))), false);
});

test('drift: tempo that moves, jumps, or a part counted double', () => {
  const ramp = Array.from({ length: 300 }, (_, i) => 60 / (120 + 8 * (1 - Math.abs(i / 149.5 - 1))));
  assert.equal(hasTempoDrift(song(after(ramp))), true);
  assert.equal(hasTempoDrift(song(after([...rep(0.5, 150), ...rep(60 / 128, 150)]))), true);
  assert.equal(hasTempoDrift(song(after([...rep(0.5, 200), ...rep(0.25, 40)]))), true);
});
