import { AnalysisModel, AnalysisResult, AudioMetadata, BeatItem, ActivationPoint } from '../types/analyzer';
import { bandEvidence } from './beatEvidence';
import { localBpms, tempoStats } from './beatStats';
import { BackendHealth, getBackendHealth } from './localBackend';
import { songIdOf } from './savedWork';

/** An error whose text comes from the language files (key under web.*), translated where it is shown. */
export class LocalizedError extends Error {
  constructor(public key: string, public params: Record<string, string | number> = {}) {
    super(key);
  }
}

/** The server does not answer before the analysis (down) or stopped in the middle of it (lost). */
export class ServerGoneError extends LocalizedError {
  constructor(public when: 'down' | 'lost') {
    super(`web.error.server_${when}`);
  }
}

/** Analysis in the local server; the answer is its JSON. Cancelled with `signal`: AbortError, whatever arrives later. */
export async function analyzeOnServer(
  file: File | Blob,
  fileName: string,
  options: { model: AnalysisModel; smoothBars?: boolean; protect?: number },
  signal?: AbortSignal
): Promise<AnalysisResult> {
  const formData = new FormData();
  formData.append('audio', file, fileName);
  const params = new URLSearchParams();
  if (options.smoothBars === false) params.set('smoothBars', '0');
  if (options.protect !== undefined) params.set('protect', String(options.protect));
  if (options.model !== 'beat_this') params.set('model', options.model);
  const url = params.toString() ? `/api/analyze?${params}` : '/api/analyze';
  let resp: Response;
  let data;
  try {
    resp = await fetch(url, { method: 'POST', body: formData, signal });
    data = await resp.json().catch((err) => {
      if (resp.ok) throw err;
      return null;
    });
  } catch {
    signal?.throwIfAborted();
    throw new ServerGoneError('lost');
  }
  signal?.throwIfAborted();
  if (!resp.ok) throw new LocalizedError('web.error.server_failed', { message: data?.error || `HTTP ${resp.status}` });
  return data;
}

/**
 * Advanced Music Beat & Downbeat Analyzer
 * Modeled on CPJKU beat_this (Beat & Downbeat Tracking with Transformers)
 * and fosfrancesco/md_beat_this (Masked Diffusion Beat Tracking, CC BY-NC 4.0)
 * Computes Beat Activation Functions (BAF), Downbeat Activation Functions (DAF),
 * Dynamic Tempo Curves, Meter/Time Signature Estimation, and Waveform Peaks.
 */

export async function analyzeAudioFile(
  file: File | Blob,
  fileName: string = 'audio.mp3',
  // key under web.progress.* of the language files, params for its placeholders
  onStage?: (key: string, params?: Record<string, string | number>) => void,
  // browser: the rough analysis in the browser, only when the user asked for it; onServer: the server state found
  // protect: protection of clear "1"s for the smoothing (0.5 ... 1); audioBuffer: already decoded, skip decoding;
  // signal: cancelled = AbortError, no later stage and no result
  options: {
    smoothBars?: boolean;
    browser?: boolean;
    onServer?: (health: BackendHealth | null) => void;
    protect?: number;
    audioBuffer?: AudioBuffer;
    model?: AnalysisModel;
    signal?: AbortSignal;
  } = {}
  // songId: content of the file (saved work); null: already decoded or no crypto in this browser
): Promise<{ result: AnalysisResult; audioBuffer: AudioBuffer; songId: string | null }> {
  const model: AnalysisModel = options.model === 'md_beat_this' ? 'md_beat_this' : 'beat_this';
  const modelLabel = model === 'md_beat_this' ? 'Masked Diffusion md_beat_this' : 'CPJKU beat_this';
  const stage = (key: string) => {
    options.signal?.throwIfAborted();
    onStage?.(`web.progress.${key}`, { model: modelLabel });
  };
  if (!options.browser) {
    stage('connect');
    const health = await getBackendHealth();
    options.onServer?.(health);
    if (!health) throw new ServerGoneError('down');
  }
  let audioBuffer: AudioBuffer;
  let songId: string | null = null;
  let head: Uint8Array | null = null;
  try {
    if (options.audioBuffer) {
      audioBuffer = options.audioBuffer;
    } else {
      stage('load');
      const arrayBuffer = await file.arrayBuffer();
      head = new Uint8Array(arrayBuffer.slice(0, 4 * 1024 * 1024)); // an ID3 tag may hold a cover picture
      if (globalThis.crypto?.subtle) songId = await songIdOf(arrayBuffer);
      stage('decode');
      const audioCtx = new (window.AudioContext ||
        (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext)();
      try {
        audioBuffer = await audioCtx.decodeAudioData(arrayBuffer);   // takes the buffer over: no second copy of the file
      } finally {
        audioCtx.close();   // else every loaded song leaves a running context behind
      }
    }
  } catch (err) {
    options.signal?.throwIfAborted();
    console.error('AudioContext decode error:', err);
    // Resolve test 0.2.14: a whole album of FLAC files had an ID3 tag in front of "fLaC"; browser and Resolve
    // refused them. Say so instead of the general message.
    if (head && isFlacWithId3(head)) throw new LocalizedError('web.error.decode_flac_id3', { file: fileName });
    throw new LocalizedError('web.error.decode', { file: fileName });
  }

  const duration = audioBuffer.duration;
  const sampleRate = audioBuffer.sampleRate;
  const channels = audioBuffer.numberOfChannels;

  const waveformPeaks = extractWaveformPeaks(audioBuffer, 2400);

  if (!options.browser) {
    stage('inference');
    const data = await analyzeOnServer(
      file,
      fileName,
      { model, smoothBars: options.smoothBars, protect: options.protect },
      options.signal
    );
    const peaks = Array.isArray(data.waveformPeaks) ? new Float32Array(data.waveformPeaks) : waveformPeaks;
    return {
      result: { ...data, selectedModel: data.selectedModel ?? model, waveformPeaks: peaks.length > 0 ? peaks : waveformPeaks },
      audioBuffer,
      songId,
    };
  }

  stage('browser');
  await new Promise((r) => setTimeout(r, 50));   // show the text first: the analysis blocks the page
  options.signal?.throwIfAborted();
  // the same band curves as the beat evidence (zero-phase filters, see dsp.ts) – one signal chain in the app
  const bands = bandEvidence(audioBuffer);

  const { baf, daf, frameRate } = computeActivationFunctions(bands.lowOnset, bands.midOnset, bands.highOnset, bands.frameRate);

  const globalBpmEstimate = Math.round(estimateTempoFromActivation(baf, frameRate) * 10) / 10;

  const { beats, downbeats, timeSig } = trackBeatsAndDownbeats(
    baf,
    daf,
    frameRate,
    duration,
    globalBpmEstimate
  );

  const tempo = tempoStats(beats.map((b) => b.time), globalBpmEstimate);

  const activationCurve = downsampleActivationCurve(baf, frameRate, 10000);

  const fileFormat = detectFormat(fileName, file.type);
  const metadata: AudioMetadata = {
    fileName,
    fileSize: file.size,
    duration,
    sampleRate,
    channels,
    format: fileFormat,
  };

  const totalBars = downbeats.length;
  const totalBeats = beats.length;

  const result: AnalysisResult = {
    engine: model === 'md_beat_this' ? 'Browser MIR (Fallback, md_beat_this)' : 'Browser MIR (Fallback)',
    engineInfo: { id: 'browser', device: null, gpu: null, fallbackReason: 'no_server' },
    selectedModel: model,
    metadata,
    beats,
    downbeats,
    ...tempo,
    timeSignature: timeSig,
    totalBeats,
    totalBars,
    activationCurve,
    activationSource: 'onset',
    waveformPeaks,
    waveformDuration: duration,
  };

  return { result, audioBuffer, songId };
}

function detectFormat(name: string, mime: string): string {
  const ext = name.split('.').pop()?.toUpperCase();
  if (ext && ['MP3', 'WAV', 'FLAC', 'AAC', 'M4A', 'OGG', 'WEBM'].includes(ext)) {
    return ext === 'M4A' ? 'AAC (M4A)' : ext;
  }
  if (mime.includes('flac')) return 'FLAC';
  if (mime.includes('wav')) return 'WAV';
  if (mime.includes('mp3') || mime.includes('mpeg')) return 'MP3';
  if (mime.includes('aac') || mime.includes('mp4')) return 'AAC';
  if (mime.includes('ogg')) return 'OGG';
  return 'AUDIO';
}

function extractWaveformPeaks(buffer: AudioBuffer, numBuckets: number): Float32Array {
  const numChannels = buffer.numberOfChannels;
  const totalLength = buffer.length;
  const bucketSize = Math.max(1, Math.floor(totalLength / numBuckets));
  const peaks = new Float32Array(numBuckets * 2); // [min0, max0, min1, max1, ...]

  const channelsData = [];
  for (let c = 0; c < numChannels; c++) {
    channelsData.push(buffer.getChannelData(c));
  }

  for (let i = 0; i < numBuckets; i++) {
    const start = i * bucketSize;
    const end = Math.min(start + bucketSize, totalLength);
    let min = 0;
    let max = 0;

    for (let j = start; j < end; j += 4) {
      // Step by 4 for high speed while capturing transients
      let val = 0;
      for (let c = 0; c < numChannels; c++) {
        val += channelsData[c][j] / numChannels;
      }
      if (val < min) min = val;
      if (val > max) max = val;
    }

    peaks[i * 2] = min;
    peaks[i * 2 + 1] = max;
  }

  return peaks;
}

/**
 * Computes Beat & Downbeat Activation Functions using multi-band spectral flux
 * and temporal transformer-like receptive field convolutions.
 */
function computeActivationFunctions(
  low: Float32Array,
  mid: Float32Array,
  high: Float32Array,
  frameRate: number
): { baf: Float32Array; daf: Float32Array; frameRate: number } {
  const n = low.length;
  const baf = new Float32Array(n);
  const daf = new Float32Array(n);
  for (let f = 0; f < n; f++) {
    // beats: all hits; downbeats: mostly the kick, a little of the snare body
    baf[f] = low[f] * 1.4 + mid[f] * 1.8 + high[f] * 0.8;
    daf[f] = low[f] * 2.2 + mid[f] * 0.6;
  }
  normalizeActivation(baf);
  normalizeActivation(daf);
  // temporal smoothing & contrast, so the tracker below finds clear peaks
  enhanceActivationPeaks(baf, frameRate, 0.08);
  enhanceActivationPeaks(daf, frameRate, 0.12);
  return { baf, daf, frameRate };
}

function normalizeActivation(arr: Float32Array) {
  let max = 0.000001;
  for (let i = 0; i < arr.length; i++) {
    if (arr[i] > max) max = arr[i];
  }
  for (let i = 0; i < arr.length; i++) {
    arr[i] = arr[i] / max;
  }
}

function enhanceActivationPeaks(arr: Float32Array, frameRate: number, windowSec: number) {
  const halfWin = Math.max(1, Math.floor((windowSec * frameRate) / 2));
  const temp = new Float32Array(arr.length);

  for (let i = 0; i < arr.length; i++) {
    let localSum = 0;
    let count = 0;
    const start = Math.max(0, i - halfWin);
    const end = Math.min(arr.length, i + halfWin + 1);

    for (let j = start; j < end; j++) {
      localSum += arr[j];
      count++;
    }
    const localMean = localSum / count;
    // Adaptive thresholding: emphasize sharp peaks above local average
    const diff = arr[i] - localMean;
    temp[i] = diff > 0 ? Math.pow(diff, 1.4) : 0;
  }

  normalizeActivation(temp);
  for (let i = 0; i < arr.length; i++) {
    // Sigmoidal sharpening
    arr[i] = 1 / (1 + Math.exp(-8 * (temp[i] - 0.28)));
  }
  normalizeActivation(arr);
}

/**
 * Autocorrelation tempo estimator with octave disambiguation
 */
export function estimateTempoFromActivation(activation: Float32Array, frameRate: number): number {
  // Search lag range corresponding to 55 BPM to 210 BPM
  const minLag = Math.floor((60 / 210) * frameRate);
  const maxLag = Math.floor((60 / 55) * frameRate);
  const numLags = maxLag - minLag + 1;
  const ac = new Float32Array(numLags);

  const step = 2;
  const N = activation.length;   // the whole song: a long quiet intro must not hide the tempo

  for (let lag = minLag; lag <= maxLag; lag++) {
    let sum = 0;
    let count = 0;
    for (let i = 0; i < N - lag; i += step) {
      sum += activation[i] * activation[i + lag];
      count++;
    }
    ac[lag - minLag] = sum / (count || 1);
  }

  // Find dominant peak
  let bestLag = minLag;
  let bestVal = -1;

  for (let i = 1; i < ac.length - 1; i++) {
    if (ac[i] > ac[i - 1] && ac[i] > ac[i + 1] && ac[i] > bestVal) {
      bestVal = ac[i];
      bestLag = minLag + i;
    }
  }

  // Tempo octave weighting (prefer human danceable tempo ~ 90-135 BPM)
  const candidateBpm = (60 * frameRate) / bestLag;

  if (candidateBpm < 70) {
    // Check if double tempo has strong resonance
    const doubleLag = Math.round(bestLag / 2);
    if (doubleLag >= minLag && doubleLag <= maxLag) {
      const doubleVal = ac[doubleLag - minLag];
      if (doubleVal > bestVal * 0.65) {
        return candidateBpm * 2;
      }
    }
  } else if (candidateBpm > 155) {
    // Check half tempo
    const halfLag = Math.round(bestLag * 2);
    if (halfLag <= maxLag) {
      const halfVal = ac[halfLag - minLag];
      if (halfVal > bestVal * 0.75) {
        return candidateBpm / 2;
      }
    }
  }

  return candidateBpm;
}

/**
 * Dynamic beat tracking & meter identification
 */
function trackBeatsAndDownbeats(
  baf: Float32Array,
  daf: Float32Array,
  frameRate: number,
  duration: number,
  estimatedBpm: number
): {
  beats: BeatItem[];
  downbeats: BeatItem[];
  timeSig: { numerator: number; denominator: number; name: string; barShare: number | null };
} {
  const beatPeriodFrames = (60 * frameRate) / estimatedBpm;
  const minInterval = Math.floor(beatPeriodFrames * 0.65);
  const maxInterval = Math.floor(beatPeriodFrames * 1.35);

  // Dynamic programming peak tracker
  const beatFrames: number[] = [];
  let currentFrame = 0;

  // Find first strong onset within first 2 seconds
  const firstWindowEnd = Math.min(baf.length, Math.floor(frameRate * 2.0));
  let maxInitVal = 0.2;
  let initFrame = Math.floor(beatPeriodFrames * 0.5);

  for (let f = 5; f < firstWindowEnd; f++) {
    if (baf[f] > maxInitVal && baf[f] > baf[f - 1] && baf[f] > baf[f + 1]) {
      maxInitVal = baf[f];
      initFrame = f;
    }
  }

  beatFrames.push(initFrame);
  currentFrame = initFrame;

  // Iteratively advance by beat period looking for local maximum of BAF
  while (currentFrame + minInterval < baf.length) {
    const searchStart = Math.min(baf.length - 1, currentFrame + minInterval);
    const searchEnd = Math.min(baf.length - 1, currentFrame + maxInterval);

    let bestF = currentFrame + Math.round(beatPeriodFrames);
    let bestScore = -1000;

    for (let f = searchStart; f <= searchEnd; f++) {
      const activationScore = baf[f];
      // Gaussian prior centered around expected interval
      const distFromExpected = Math.abs(f - (currentFrame + beatPeriodFrames));
      const penalty = Math.pow(distFromExpected / (beatPeriodFrames * 0.4), 2);
      const totalScore = activationScore - penalty * 0.4;

      if (totalScore > bestScore) {
        bestScore = totalScore;
        bestF = f;
      }
    }

    if (bestF <= currentFrame) {
      bestF = currentFrame + Math.round(beatPeriodFrames);
    }

    beatFrames.push(bestF);
    currentFrame = bestF;
  }

  // Determine Time Signature (3/4 vs 4/4 vs 2/4)
  // By analyzing downbeat activation periodic autocorrelation at lags 3, 4, 6
  let score3 = 0;
  let score4 = 0;
  let score2 = 0;

  for (let i = 0; i < beatFrames.length; i++) {
    const f0 = beatFrames[i];
    const d0 = daf[f0] || 0;

    if (i + 3 < beatFrames.length) {
      const d3 = daf[beatFrames[i + 3]] || 0;
      score3 += d0 * d3;
    }
    if (i + 4 < beatFrames.length) {
      const d4 = daf[beatFrames[i + 4]] || 0;
      score4 += d0 * d4;
    }
    if (i + 2 < beatFrames.length) {
      const d2 = daf[beatFrames[i + 2]] || 0;
      score2 += d0 * d2;
    }
  }

  // Normalize scores
  const count = Math.max(1, beatFrames.length);
  score3 /= count;
  score4 /= count;
  score2 /= count;

  // Detect 3/4 waltz if score3 is noticeably stronger than score4
  const meterBeats = score3 > score4 * 1.15 ? 3 : 4;

  // Find the optimal downbeat phase (offset 0, 1, ..., meterBeats - 1)
  let bestPhase = 0;
  let maxPhaseEnergy = -1;

  for (let phase = 0; phase < meterBeats; phase++) {
    let phaseEnergy = 0;
    for (let i = phase; i < beatFrames.length; i += meterBeats) {
      const f = beatFrames[i];
      phaseEnergy += daf[f] * 1.5 + baf[f] * 0.5;
    }
    if (phaseEnergy > maxPhaseEnergy) {
      maxPhaseEnergy = phaseEnergy;
      bestPhase = phase;
    }
  }

  // Construct beat items
  const beats: BeatItem[] = [];
  const downbeats: BeatItem[] = [];

  let currentBar = 1;
  const times = beatFrames.map((f) => Math.round((f / frameRate) * 1000) / 1000);
  const bpms = localBpms(times, estimatedBpm);

  for (let i = 0; i < beatFrames.length; i++) {
    const time = times[i];
    
    // Beat index in bar: 1, 2, 3, 4...
    const beatIndexInBar = ((i - bestPhase) % meterBeats + meterBeats) % meterBeats + 1;
    const isDownbeat = beatIndexInBar === 1;

    const deltaMs = i > 0 ? Math.round((time - times[i - 1]) * 1000) : 0;

    if (isDownbeat && i > 0) {
      currentBar++;
    }

    const beatItem: BeatItem = {
      id: i + 1,
      time,
      beatInBar: beatIndexInBar,
      barIndex: currentBar,
      isDownbeat,
      confidence: null, // only beat_this gives a confidence
      instantBpm: bpms[i],
      deltaMs,
    };

    beats.push(beatItem);
    if (isDownbeat) {
      downbeats.push(beatItem);
    }

  }

  const timeSig = {
    numerator: meterBeats,
    denominator: 4,
    name: `${meterBeats}/4`,
    barShare: null, // downbeats are set every 3rd/4th beat here: a share of those bars says nothing
  };

  return { beats, downbeats, timeSig };
}

/** Onset strength of the browser analysis: the highest value of each block at its own time; no downbeat curve. */
export function downsampleActivationCurve(baf: Float32Array, frameRate: number, targetPoints: number): ActivationPoint[] {
  const step = Math.max(1, Math.ceil(baf.length / targetPoints));
  const points: ActivationPoint[] = [];
  for (let start = 0; start < baf.length; start += step) {
    let f = start;
    for (let i = start; i < Math.min(start + step, baf.length); i++) if (baf[i] > baf[f]) f = i;
    points.push({
      time: Math.round((f / frameRate) * 1000) / 1000,
      beatActivation: Math.round(baf[f] * 100) / 100,
      downbeatActivation: null,
    });
  }
  return points;
}

/** FLAC with an ID3v2 tag in front of the "fLaC" marker (not allowed by the format). */
export function isFlacWithId3(head: Uint8Array): boolean {
  if (head.length < 14 || head[0] !== 0x49 || head[1] !== 0x44 || head[2] !== 0x33) return false; // "ID3"
  const size = ((head[6] & 0x7f) << 21) | ((head[7] & 0x7f) << 14) | ((head[8] & 0x7f) << 7) | (head[9] & 0x7f);
  const start = 10 + size + (head[5] & 0x10 ? 10 : 0);
  if (start + 4 > head.length) return false;
  return head[start] === 0x66 && head[start + 1] === 0x4c && head[start + 2] === 0x61 && head[start + 3] === 0x43;
}
