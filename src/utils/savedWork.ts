import { EngineInfo } from '../types/analyzer';
import { GridOp } from './beatTransforms';
import { CueMark } from './cues';

/** Grid corrections and cues of one visit to a song, kept in this browser. */
export interface SavedWork {
  id: number;              // the visit: start time (ms)
  song: string;            // content of the file, see songIdOf
  engine: EngineInfo['id'];   // the steps fit the beats of this analysis
  smooth: boolean;
  protect: number;
  savedAt: number;
  ops: GridOp[];
  cues: CueMark[];         // where the key was pressed, not the beat
}

export const MAX_WORKS = 50;
const STORAGE_WORK_KEY = 'beatanalyzer.work';

/** SHA-256 of the file (hex, lower case): the same song under another name is recognised, another song is not. */
export async function songIdOf(data: ArrayBuffer): Promise<string> {
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', data));
  return Array.from(hash, (b) => b.toString(16).padStart(2, '0')).join('');
}

/** All entries, newest first; unusable ones are skipped. */
function read(): SavedWork[] {
  try {
    const list = JSON.parse(localStorage.getItem(STORAGE_WORK_KEY) ?? '[]');
    if (!Array.isArray(list)) return [];
    return list.filter((w) => w && w.song && w.engine && Array.isArray(w.ops) && Array.isArray(w.cues));
  } catch {
    return [];
  }
}

/** Storage full: the oldest entries go. When not even the newest fits, the storage stays as it was. */
function write(works: SavedWork[]): void {
  for (let n = Math.min(works.length, MAX_WORKS); n >= Math.min(works.length, 1); n--) {
    try {
      localStorage.setItem(STORAGE_WORK_KEY, JSON.stringify(works.slice(0, n)));
      return;
    } catch {
      // full or blocked: try with one entry less
    }
  }
}

/** Replaces the entry of this visit; without corrections and cues it is removed. */
export function putWork(work: SavedWork): void {
  const others = read().filter((w) => w.id !== work.id);
  write((work.ops.length + work.cues.length > 0 ? [work, ...others] : others).sort((a, b) => b.savedAt - a.savedAt));
}

export function removeWork(id: number): void {
  write(read().filter((w) => w.id !== id));
}

/** Newest work of this song with the same engine, else the newest one of a model; `visit`: not this entry. */
export function findWork(song: string, engine: EngineInfo['id'], visit?: number): SavedWork | null {
  const works = read().filter((w) => w.song === song && w.id !== visit);
  return works.find((w) => w.engine === engine) ?? works.find((w) => w.engine === 'beat_this' || w.engine === 'md_beat_this') ?? null;
}
