const assert = require('node:assert/strict');
const test = require('node:test');
const { compactKeys: compact, buildSections } = require('../lib/ShortcutTransforms.js');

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
  const { markSequences } = require('../lib/ShortcutTransforms.js');
  assert.equal(markSequences('Ctrl + X Ctrl + K'), 'Ctrl + X then Ctrl + K');
  assert.equal(markSequences('Ctrl + X Enter'), 'Ctrl + X then Enter');
  assert.equal(markSequences('Shift + Page Up / Ctrl + Space then C'), 'Shift + Page Up / Ctrl + Space then C');
  assert.equal(markSequences('Ctrl + Shift + Z'), 'Ctrl + Shift + Z');
});

test('XF86 hardware keys render as Nerd Font icons instead of XF86 names', () => {
  assert.equal(compact('XF86AudioRaiseVolume'), '\uf028');
  assert.equal(compact('ALT + XF86AudioLowerVolume'), '⌥\u202f\uf027');
  assert.equal(compact('XF86AudioMute'), '\ueee8');
  assert.equal(compact('XF86AudioMicMute'), '\uf131');
  assert.equal(compact('SHIFT ALT + XF86AudioPlay'), '⌥\u202f⇧\u202f\uf04b');
  assert.equal(compact('XF86MonBrightnessUp / XF86MonBrightnessDown'), '\uf185+ / \uf185-');
  assert.equal(compact('XF86KbdBrightnessUp'), '\uf11c+');
  assert.equal(compact('XF86PowerOff'), '\uf011');
  assert.equal(compact('XF86UnknownKey'), 'UnknownKey');
});

test('left and right modifier keys render as compact L/R modifier caps without duplicate prefixes', () => {
  assert.equal(compact('ALT + Alt_R'), 'R⌥');
  assert.equal(compact('Alt_L'), 'L⌥');
  assert.equal(compact('CTRL + Control_R'), 'R⌃');
  assert.equal(compact('Control_L'), 'L⌃');
  assert.equal(compact('SHIFT + Shift_R'), 'R⇧');
  assert.equal(compact('SUPER + Super_L'), 'L❖');
  assert.equal(compact('ISO_Level3_Shift'), '⇨');
  assert.equal(compact('ISO_Level3_Shift + A'), '⇨\u202fA');
  assert.equal(compact('Alt_r'), 'R⌥');
});

test('ISO/Euro punctuation, keypad keys, and Omarchy code binds compact cleanly', () => {
  assert.equal(compact('SUPER + Less / SUPER + Greater'), '❖\u202f< / ❖\u202f>');
  assert.equal(compact('CTRL + KP_Add / CTRL + KP_Subtract'), '⌃\u202fNum+ / ⌃\u202fNum-');
  assert.equal(compact('SUPER + CTRL + code:61'), '❖\u202f⌃\u202f/');
  assert.equal(compact('SUPER + CTRL + code:60'), '❖\u202f⌃\u202f.');
  assert.equal(compact('SUPER + code:34 / SUPER + code:35'), '❖\u202f[ / ❖\u202f]');
  assert.equal(compact('SUPER + code:34 / SUPER + code:35', 'qwertz'), '❖\u202fÜ / ❖\u202f+');
  assert.equal(compact('SUPER + CTRL + code:61', 'qwertz'), '❖\u202f⌃\u202f-');
  assert.equal(compact('SUPER + code:34 / SUPER + code:35', 'azerty'), '❖\u202f^ / ❖\u202f$');
  assert.equal(compact('SUPER + CTRL + code:60 / SUPER + CTRL + code:61', 'azerty'), '❖\u202f⌃\u202f: / ❖\u202f⌃\u202f!');
  assert.equal(compact('SUPER + NumberSign / SUPER + AsciiTilde'), '❖\u202f# / ❖\u202f~');
});

test('equivalentKeyRank keeps XF86 keys ranked after icons are mapped', () => {
  const rows = [
    { keys: 'Ctrl + C / A / XF86Copy / F2', action: 'Copy', equivalentKeys: true },
  ];
  const [section] = buildSections([{ shortcuts: rows }], { allChords: true, ungrouped: true });
  assert.equal(section.shortcuts[0].keys, 'Ctrl + C / F2 / XF86Copy / A');
});
