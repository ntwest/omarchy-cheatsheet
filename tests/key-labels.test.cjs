const assert = require('node:assert/strict');
const test = require('node:test');
const { compactKeys: compact, buildSections } = require('../ShortcutTransforms.js');

test('Insert, Delete and all installed Page Up/Down spellings are compact', () => {
  assert.equal(compact('Insert / Delete'), 'Ins / Del');
  for (const value of ['Page Up', 'PAGE_UP', 'PageUp', 'PgUp', 'Prior'])
    assert.equal(compact(value), 'Pg↑');
  for (const value of ['Page Down', 'PAGE_DOWN', 'PageDown', 'PgDown', 'Next'])
    assert.equal(compact(value), 'Pg↓');
});

test('punctuation key names become their literal symbols', () => {
  for (const [name, symbol] of Object.entries({
    COMMA: ',', PERIOD: '.', BRACKETLEFT: '[', BRACKETRIGHT: ']',
    PARENLEFT: '(', PARENRIGHT: ')', BRACELEFT: '{', BRACERIGHT: '}',
    SEMICOLON: ';', COLON: ':', SLASH: '/', BACKSLASH: '\\',
    MINUS: '-', EQUAL: '=', PLUS: '+',
  })) assert.equal(compact(name), symbol);
  assert.equal(compact('Super + COMMA'), '❖\u202f,');
});

test('mouse button names use familiar abbreviations', () => {
  assert.equal(compact('SUPER + LEFT MOUSE BUTTON'), '❖\u202fLMB');
  assert.equal(compact('Middle Mouse Button / Right Mouse Button'), 'MMB / RMB');
});

test('ordinary chords display Super, Ctrl, Alt, Shift before the key', () => {
  assert.equal(compact('Shift + Alt + Super + Control + K'), '❖\u202f⌃\u202f⌥\u202f⇧\u202fK');
  assert.equal(compact('SHIFT CTRL + / / Alt+Ctrl+X'), '⌃\u202f⇧\u202f/ / ⌃\u202f⌥\u202fX');
});

test('explicit prefix and multi-stroke sequences keep their written order', () => {
  assert.equal(compact('Shift + Ctrl + Space then Alt + Ctrl + X / Alt + Ctrl + T'),
    '⇧\u202f⌃\u202fSpace then ⌥\u202f⌃\u202fX / ⌃\u202f⌥\u202fT');
  assert.equal(compact('Shift + Ctrl + X, Alt + Ctrl + S'), '⇧\u202f⌃\u202fX, ⌥\u202f⌃\u202fS');
  assert.equal(compact('Alt + Super'), '⌥\u202f❖');
});

test('equivalent fallbacks sort after the preferred shortcut without moving other rows', () => {
  const rows = [
    { keys: 'Z / B / F10 / 2 / F2 / A / Enter / 0', action: 'Same action', equivalentKeys: true },
    { keys: 'Z / X / A', action: 'Previous / next / first' },
    { keys: 'Ctrl + B then Z / F10 / F2', action: 'Prefix action', equivalentKeys: true },
  ];
  const [section] = buildSections([{ shortcuts: rows }], { allChords: true, ungrouped: true });
  assert.deepEqual(section.shortcuts.map(row => row.keys),
    ['Z / F2 / F10 / Enter / 0 / 2 / A / B', rows[1].keys, rows[2].keys]);
});

test('mouse wheel bindings read as wheel directions', () => {
  assert.equal(compact('SUPER ALT + mouse_up / SUPER ALT + mouse_down'), '❖ ⌥ WheelUp / ❖ ⌥ WheelDown');
});

test('a space between two chords marks a two-step sequence', () => {
  const { markSequences } = require('../ShortcutTransforms.js');
  assert.equal(markSequences('Ctrl + X Ctrl + K'), 'Ctrl + X then Ctrl + K');
  assert.equal(markSequences('Ctrl + X Enter'), 'Ctrl + X then Enter');
  assert.equal(markSequences('Shift + Page Up / Ctrl + Space then C'), 'Shift + Page Up / Ctrl + Space then C');
  assert.equal(markSequences('Ctrl + Shift + Z'), 'Ctrl + Shift + Z');
});
