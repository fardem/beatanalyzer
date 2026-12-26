import { test } from 'node:test';
import assert from 'node:assert/strict';
import { analyzeAudioFile, analyzeOnServer, downsampleActivationCurve, estimateTempoFromActivation } from './audioAnalyzer';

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

/** Runs `run` with this instead of the network; a rejected promise is a broken connection. */
async function withFetch<T>(answer: () => Promise<Response>, run: () => Promise<T>): Promise<T> {
  const real = globalThis.fetch;
  globalThis.fetch = answer as typeof fetch;
  try { return await run(); } finally { globalThis.fetch = real; }
}
const refused = () => Promise.reject(new TypeError('Failed to fetch'));
const song = new Blob(['x']);

test('server not running: an error, never a silent browser analysis', async () => {
  await withFetch(refused, () => assert.rejects(analyzeAudioFile(song, 'a.wav'), { key: 'web.error.server_down' }));
});
test('server gone in the middle of the analysis: its own error', async () => {
  const cut = async () => new Response(new ReadableStream({ start: (c) => c.error(new TypeError('network error')) }));
  for (const answer of [refused, cut, async () => new Response('{"beats": [')])
    await withFetch(answer, () => assert.rejects(analyzeOnServer(song, 'a.wav', { model: 'beat_this' }), { key: 'web.error.server_lost' }));
});
test('an error of the analysis on the server is shown with its text', async () => {
  for (const [body, message] of [['{"error": "no audio"}', 'no audio'], ['<html>', 'HTTP 500']])
    await withFetch(async () => new Response(body, { status: 500 }), () =>
      assert.rejects(analyzeOnServer(song, 'a.wav', { model: 'beat_this' }), { key: 'web.error.server_failed', params: { message } }));
});

test('cancelled: a late answer is dropped, also a late failure', async () => {
  for (const late of [async () => new Response('{"beats": []}'), refused]) {
    const run = new AbortController();
    await withFetch(async () => { run.abort(); return late(); }, () =>
      assert.rejects(analyzeOnServer(song, 'a.wav', { model: 'beat_this' }, run.signal), { name: 'AbortError' }));
  }
});
test('cancelled: no later stage is reported', async () => {
  const run = new AbortController();
  const stages: string[] = [];
  await withFetch(async () => { run.abort(); return new Response('{"status": "online"}'); }, () =>
    assert.rejects(analyzeAudioFile(song, 'a.wav', (key) => stages.push(key), { signal: run.signal }), { name: 'AbortError' }));
  assert.deepEqual(stages, ['web.progress.connect']);
});
test('cancelled just before the browser analysis: no result', async () => {
  const run = new AbortController();
  const audioBuffer = { duration: 4, length: 32000, sampleRate: 8000, numberOfChannels: 1,
    getChannelData: () => new Float32Array(32000) } as unknown as AudioBuffer;
  await assert.rejects(analyzeAudioFile(song, 'a.wav', () => setTimeout(() => run.abort()),
    { browser: true, audioBuffer, signal: run.signal }), { name: 'AbortError' });
});
