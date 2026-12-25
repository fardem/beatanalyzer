import { test } from 'node:test';
import assert from 'node:assert/strict';
import { isTextField, isUndoKey, shortcutsOff, stepKey } from './keyboard';

const el = (tagName: string, type = '') => ({ tagName, type }) as unknown as EventTarget;

test('keys work after a slider, checkbox or button, never in a text field', () => {
  for (const type of ['range', 'checkbox', 'radio', 'button', 'file']) assert.equal(isTextField(el('INPUT', type)), false, type);
  for (const tag of ['BUTTON', 'SELECT', 'BODY', 'CANVAS']) assert.equal(isTextField(el(tag)), false, tag);
  assert.equal(isTextField(null), false);
  for (const type of ['text', 'search', 'number', 'email', 'password', 'url']) assert.equal(isTextField(el('INPUT', type)), true, type);
  assert.equal(isTextField(el('TEXTAREA')), true);
  assert.equal(isTextField({ tagName: 'DIV', isContentEditable: true } as unknown as EventTarget), true);
});

test('no shortcut while a dialog is open or in a text field', () => {
  const page = (dialog: object | null) =>
    Object.defineProperty(globalThis, 'document', { value: { querySelector: (s: string) => (s === 'dialog[open]' ? dialog : null) }, configurable: true });
  page(null);
  assert.equal(shortcutsOff(el('BUTTON')), false);
  assert.equal(shortcutsOff(el('INPUT', 'text')), true);
  page({});
  assert.equal(shortcutsOff(el('BODY')), true);
});

const press = (key: string, target = el('BODY'), more = {}) =>
  stepKey({ key, target, shiftKey: false, ctrlKey: false, metaKey: false, altKey: false, ...more } as KeyboardEvent);

test('arrow keys step from beat to beat, with Shift from "1" to "1"', () => {
  assert.deepEqual(press('ArrowRight'), { dir: 1, downbeat: false });
  assert.deepEqual(press('ArrowLeft', el('BUTTON'), { shiftKey: true }), { dir: -1, downbeat: true });
  assert.equal(press('ArrowUp'), null);
  assert.equal(press('ArrowLeft', el('BODY'), { altKey: true }), null);   // Alt+left: back in the browser
});
test('sliders and lists keep their arrow keys', () => {
  for (const target of [el('INPUT', 'range'), el('INPUT', 'radio'), el('SELECT')]) assert.equal(press('ArrowRight', target), null);
  assert.deepEqual(press('ArrowRight', el('INPUT', 'checkbox')), { dir: 1, downbeat: false });
});
test('Ctrl+Z by the letter, not by the place of the key (German keyboard: Z and Y swapped)', () => {
  const undo = (more: object) =>
    isUndoKey({ key: 'z', code: 'KeyY', shiftKey: false, ctrlKey: false, metaKey: false, altKey: false, ...more } as KeyboardEvent);
  assert.deepEqual([undo({ ctrlKey: true }), undo({ metaKey: true })], [true, true]);
  assert.deepEqual([undo({ ctrlKey: true, key: 'y', code: 'KeyZ' }), undo({}), undo({ ctrlKey: true, shiftKey: true })], [false, false, false]);
});
