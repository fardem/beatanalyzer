import { test } from 'node:test';
import assert from 'node:assert/strict';
import { isTextField } from './keyboard';

const el = (tagName: string, type = '') => ({ tagName, type }) as unknown as EventTarget;

test('keys work after a slider, checkbox or button, never in a text field', () => {
  for (const type of ['range', 'checkbox', 'radio', 'button', 'file']) assert.equal(isTextField(el('INPUT', type)), false, type);
  for (const tag of ['BUTTON', 'SELECT', 'BODY', 'CANVAS']) assert.equal(isTextField(el(tag)), false, tag);
  assert.equal(isTextField(null), false);
  for (const type of ['text', 'search', 'number', 'email', 'password', 'url']) assert.equal(isTextField(el('INPUT', type)), true, type);
  assert.equal(isTextField(el('TEXTAREA')), true);
  assert.equal(isTextField({ tagName: 'DIV', isContentEditable: true } as unknown as EventTarget), true);
});
