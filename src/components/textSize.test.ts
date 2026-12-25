import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';

test('text has at least 12 px, inside the drawings 11 px', () => {
  const files = ['src/App.tsx', ...readdirSync('src/components').filter((f) => f.endsWith('.tsx')).map((f) => `src/components/${f}`)];
  const small = /text-\[(9|10|11)px\]|font = '[^']*\b(8|9|10)(\.\d)?px/g;   // (the "A-B" in the loop symbol is a mark, not text)
  assert.deepEqual(files.flatMap((f) => (readFileSync(f, 'utf8').match(small) ?? []).map((m) => `${f}: ${m}`)), []);
});
