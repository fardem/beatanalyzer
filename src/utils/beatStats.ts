import { AnalysisResult, BeatItem } from '../types/analyzer';

const RASTER_JITTER_MS = 15;   // steady songs from 70 to 180 BPM reach 14 ms by the 20 ms raster of the models alone

/**
 * How much the beat intervals wobble: standard deviation of the intervals in ms. Intervals more than 25 % away from
 * the median (a missing beat, a real tempo change) are left out – they say nothing about the evenness of the grid.
 * 0 up to RASTER_JITTER_MS: that is only the measuring error of the models. null with fewer than 8 intervals.
 */
export function intervalJitterMs(beats: BeatItem[]): number | null {
  const times = beats.map((b) => b.time).sort((a, b) => a - b);
  const iv: number[] = [];
  for (let i = 1; i < times.length; i++) iv.push(times[i] - times[i - 1]);
  if (iv.length < 8) return null;
  const sorted = [...iv].sort((a, b) => a - b);
  const median = sorted[sorted.length >> 1];
  const kept = iv.filter((d) => Math.abs(d - median) <= 0.25 * median);
  if (kept.length < 8) return null;
  const mean = kept.reduce((a, b) => a + b, 0) / kept.length;
  const variance = kept.reduce((a, d) => a + (d - mean) * (d - mean), 0) / kept.length;
  const jitter = Math.round(Math.sqrt(variance) * 10000) / 10;   // ms, one decimal
  return jitter <= RASTER_JITTER_MS ? 0 : jitter;
}

const MIN_BEAT_GAP = 0.15;   // the same limits as in backend/analyzer.py
const MAX_BEAT_GAP = 2.5;    // a longer gap (s) is a break, no tempo
const SAME_TEMPO = 0.25;     // gaps within +-25 % count as the same tempo
const LOCAL_GAPS = 8;        // tempo at a beat: its own gap and this many before and after

// whole milliseconds: the same digits as in backend/analyzer.py
const gapsOf = (times: number[]) => times.slice(1).map((t, i) => Math.round((t - times[i]) * 1000));
const usable = (gap: number) => gap >= MIN_BEAT_GAP * 1000 && gap < MAX_BEAT_GAP * 1000;

/** 60 / mean of the gaps close to the reference gap (a single gap or the median is a multiple of 20 ms). */
function bpmNear(gaps: number[], reference: number): number {
  const near = gaps.filter((g) => usable(g) && Math.abs(g - reference) <= SAME_TEMPO * reference);
  return Math.round((600000 * near.length) / near.reduce((a, g) => a + g, 0)) / 10;
}

/** false without a single usable gap (speech, silence): the tempo values are then only placeholders. */
export function hasTempo(beats: BeatItem[]): boolean {
  return gapsOf(beats.map((b) => b.time)).some(usable);
}

function mainBpm(times: number[], fallback: number): number {
  const gaps = gapsOf(times).filter(usable).sort((a, b) => a - b);
  return gaps.length ? bpmNear(gaps, gaps[gaps.length >> 1]) : fallback;
}

/** Tempo at each beat, averaged over the beats around it; the first beat has the value of the second. */
export function localBpms(times: number[], fallback = 120): number[] {
  const main = mainBpm(times, fallback);
  const gaps = gapsOf(times);
  const values = gaps.map((g, i) =>
    usable(g) ? bpmNear(gaps.slice(Math.max(0, i - LOCAL_GAPS), i + LOCAL_GAPS + 1), g) : main
  );
  return times.length ? [values[0] ?? main, ...values] : [];
}

export interface TempoStats {
  globalBpm: number;
  averageBpm: number;
  medianBpm: number;
  minBpm: number;
  maxBpm: number;
  tempoStability: number;
}

/** Tempo values of the song from the beat times (s); the server computes them the same way (tempo_stats). */
export function tempoStats(times: number[], fallback = 120): TempoStats {
  const main = mainBpm(times, fallback);
  const values = times.length > 1 ? localBpms(times, fallback).slice(1) : [main];
  const mean = values.reduce((a, v) => a + Math.round(v * 10), 0) / values.length / 10;
  const std = Math.sqrt(values.reduce((a, v) => a + (v - mean) * (v - mean), 0) / values.length);
  return {
    globalBpm: main,
    averageBpm: Math.round(mean * 10) / 10,
    medianBpm: main,
    minBpm: values.reduce((a, v) => Math.min(a, v)),
    maxBpm: values.reduce((a, v) => Math.max(a, v)),
    tempoStability: Math.max(0, Math.min(100, Math.round(100 - (std / mean) * 100))),
  };
}

const DRIFT_SPAN = 0.04;   // the tempo (without the outermost 5 % on both sides) moves by more than this share

/**
 * true when the tempo moves noticeably (live band, rubato, tempo change): then the tempo panel is unfolded by
 * default. Single wrong beats and the 20 ms raster of the models do not count.
 */
export function hasTempoDrift(result: Pick<AnalysisResult, 'beats' | 'globalBpm'>): boolean {
  const bpms = result.beats.slice(1).map((b) => b.instantBpm).sort((a, b) => a - b);
  if (bpms.length < 8) return false;
  const at = (share: number) => bpms[Math.round(share * (bpms.length - 1))];
  return (at(0.95) - at(0.05)) / result.globalBpm > DRIFT_SPAN;
}
