import { test } from 'node:test';
import assert from 'node:assert/strict';
import { downsampleActivationCurve, estimateTempoFromActivation } from './audioAnalyzer';

test('browser tempo estimate sees the whole song, also after a long quiet intro', () => {
  const fr = 100;
  const a = new Float32Array(fr * 120);   // 70 s nothing, then 50 s of pulses at 120 BPM
  for (let t = 70; t < 120; t += 0.5) a[Math.round(t * fr)] = 1;
  assert.ok(Math.abs(estimateTempoFromActivation(a, fr) - 120) < 2);
});

test('browser curve: a peak keeps its height and stands at its own time', () => {
  const a = new Float32Array(25000);
  a[1001] = 0.9;
  const curve = downsampleActivationCurve(a, 100, 10000);
  assert.ok(curve.length <= 10000);
  assert.deepEqual(curve.filter((p) => p.beatActivation === 0.9).map((p) => p.time), [10.01]);
});
