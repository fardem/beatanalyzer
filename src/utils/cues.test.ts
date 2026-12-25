import { test } from 'node:test';
import assert from 'node:assert/strict';
import { applyGridOps, GridOp } from './beatTransforms';
import { CueMark, placeCues } from './cues';
import { song } from './testFixtures';

const grid = (...ops: GridOp[]) => applyGridOps(song(32), ops).beats;
const times = (marks: CueMark[], ...ops: GridOp[]) => placeCues(marks, grid(...ops)).map((c) => c.time);
const half: GridOp = { kind: 'tempo', factor: 0.5 };

test('a cue sits on the nearest beat, with Shift on the nearest "1"; without any "1" on the nearest beat', () => {
  const marks = [{ time: 5.45, downbeat: true }, { time: 1.94, downbeat: false }];
  assert.deepEqual(times(marks), [2, 4.5]);
  assert.deepEqual(times(marks, { kind: 'downbeat', dir: 1 }), [2, 5]);
  assert.deepEqual(placeCues(marks, grid().map((b) => ({ ...b, isDownbeat: false }))).map((c) => c.time), [2, 5.5]);
  assert.deepEqual(placeCues(marks, []), []);
});
test('undo brings every cue back, also two that shared a beat in between', () => {
  const marks = [{ time: 1.94, downbeat: false }, { time: 2.3, downbeat: false }, { time: 2.8, downbeat: false }];
  assert.deepEqual(times(marks), [2, 2.5, 3]);
  assert.deepEqual(times(marks, half), [1.5, 2.5]);
  assert.deepEqual(placeCues(marks, grid(half))[1].marks, [marks[1], marks[2]]);   // removing it removes both
  assert.deepEqual(times(marks), [2, 2.5, 3]);
});
