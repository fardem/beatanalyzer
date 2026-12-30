import { test } from 'node:test';
import assert from 'node:assert/strict';
import { pickAudioFile } from './audioFile';

const file = (name: string, type = '') => ({ name, type }) as File;

test('the first audio file of a drop is taken', () => {
  const song = file('Küçük Şarkı.MP3');
  assert.equal(pickAudioFile([file('cover.jpg', 'image/jpeg'), song, file('b.wav')]), song);
  // the browser does not always know a type for .opus
  for (const other of [file('a.opus', 'audio/ogg'), file('b.opus'), file('clip.mp4', 'video/mp4')]) assert.equal(pickAudioFile([other]), other);
});
test('a folder or nothing is no audio file', () => {
  assert.equal(pickAudioFile([file('Songs')]), null);
  assert.equal(pickAudioFile([]), null);
});
