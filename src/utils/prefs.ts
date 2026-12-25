/** Settings the browser keeps from song to song: smoothing, volumes, metronome, speed. */
import type { PlaybackSpeed } from '../types/analyzer';

export interface Prefs {
  /** "Glätten" slider 0 ... 100 (0 = off) */
  smoothing: number;
  songVolume: number;
  clickVolume: number;
  clickOn: boolean;
  speed: PlaybackSpeed;
}

export const STORAGE_PREFS_KEY = 'beatanalyzer.prefs';
export const DEFAULT_PREFS: Prefs = { smoothing: 90, songVolume: 1, clickVolume: 0.65, clickOn: true, speed: 1 };
export const SPEEDS: PlaybackSpeed[] = [0.5, 0.75, 1.0, 1.25, 1.5];

// slider 1 ... 100 % <-> protection of clear "1"s 0.5 ... 1.0 (a "1" beat_this hears at least this sure stays)
export const toSlider = (protect: number) => Math.round((protect - 0.5) * 200);
export const toProtect = (slider: number) => Math.round((0.5 + slider / 200) * 1000) / 1000;

/** Every value on its own: what is missing or unusable gets the default. */
export function sanitizePrefs(raw: unknown): Prefs {
  const r = (raw ?? {}) as Record<string, unknown>;
  const upTo = (value: unknown, max: number, fallback: number) =>
    typeof value === 'number' && value >= 0 && value <= max ? value : fallback;
  return {
    smoothing: Math.round(upTo(r.smoothing, 100, DEFAULT_PREFS.smoothing)),
    songVolume: upTo(r.songVolume, 1, DEFAULT_PREFS.songVolume),
    clickVolume: upTo(r.clickVolume, 1, DEFAULT_PREFS.clickVolume),
    clickOn: typeof r.clickOn === 'boolean' ? r.clickOn : DEFAULT_PREFS.clickOn,
    speed: SPEEDS.find((s) => s === r.speed) ?? DEFAULT_PREFS.speed,
  };
}

export function loadPrefs(): Prefs {
  try {
    return sanitizePrefs(JSON.parse(localStorage.getItem(STORAGE_PREFS_KEY) ?? 'null'));
  } catch {
    return DEFAULT_PREFS;
  }
}

export function savePrefs(prefs: Prefs): void {
  try {
    localStorage.setItem(STORAGE_PREFS_KEY, JSON.stringify(prefs));
  } catch {
    // full or blocked: the values hold until the page is reloaded
  }
}
