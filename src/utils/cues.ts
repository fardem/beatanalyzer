import { BeatItem } from '../types/analyzer';
import { nearestBeatIndex } from './songStructure';

/** A cue mark as it was set: the playhead when the key was pressed; `downbeat`: with Shift, for the nearest "1". */
export interface CueMark {
  time: number;
  downbeat: boolean;
}

/** A cue on its beat in the present grid. Two marks can share one beat (e.g. after "Tempo ½×"). */
export interface PlacedCue {
  time: number;
  marks: CueMark[];
}

/** The cues on the beats of this grid, in time order. The marks stay as they are, so an undo brings every cue back. */
export function placeCues(marks: CueMark[], beats: BeatItem[]): PlacedCue[] {
  const byBeat = new Map<number, CueMark[]>();
  for (const mark of marks) {
    let i = nearestBeatIndex(beats, mark.time, mark.downbeat);
    if (i < 0) i = nearestBeatIndex(beats, mark.time);   // a grid without any "1"
    if (i >= 0) byBeat.set(i, [...(byBeat.get(i) ?? []), mark]);
  }
  return [...byBeat].map(([i, shared]) => ({ time: beats[i].time, marks: shared })).sort((a, b) => a.time - b.time);
}
