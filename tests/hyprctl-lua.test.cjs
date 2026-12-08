const assert = require('node:assert/strict');
const test = require('node:test');
const HyprctlLua = require('../lib/HyprctlLua.js');

const path = '/home/test/.config/omarchy/plugins/ntw.cheatsheet/ui/HeldKeys.lua';

// Hyprland parses each `hyprctl --batch` command on its own. A command that
// contains "/" has every letter before its first space read as a flag, so
// "repl ..." turns on "r" (reload everything) and rebuilds the keymap on every
// poll. Keep "/" and ";" (the batch separator) out of the command text.
test('lua string literal contains no slash or semicolon and decodes to the path', () => {
  const literal = HyprctlLua.luaString('/tmp/a;b/HeldKeys.lua');
  assert.doesNotMatch(literal, /[/;]/);
  assert.equal(literal, '"\\047tmp\\047a\\059b\\047HeldKeys.lua"');
});

test('lua string literal escapes quotes and backslashes', () => {
  assert.equal(HyprctlLua.luaString('a"b\\c'), '"a\\"b\\\\c"');
});

test('poll command has no slash, pins version 7, checks lock API, and gen/stop/lock expressions are well-formed', () => {
  const command = 'repl ' + HyprctlLua.pollExpression(path, 3);
  assert.doesNotMatch(command, /[/;]/);
  assert.match(command, /is_locked/);
  assert.match(command, /version == 7/);
  assert.match(command, /dofile\("\\047home\\047test\\047/);
  assert.match(command, /\)\)\.poll\(3\)$/);
  assert.match(HyprctlLua.genExpression(), /version == 7 and hl\._ntwCheatSheetHeld\.gen\(\) or 0$/);
  assert.equal(HyprctlLua.stopExpression(), 'hl._ntwCheatSheetHeld and hl._ntwCheatSheetHeld.stop()');
  assert.match(HyprctlLua.lockExpression(), /hl\._ntwCheatSheetHeld\.lock\(\) or hl\._ntwCheatSheetHeld\.stop\(\)/);
});

test('layoutFamily classifies QWERTY, QWERTZ, and AZERTY keymaps', () => {
  assert.equal(HyprctlLua.layoutFamily('English (US)'), 'qwerty');
  assert.equal(HyprctlLua.layoutFamily('English (UK)'), 'qwerty');
  assert.equal(HyprctlLua.layoutFamily('Swedish'), 'qwerty');
  assert.equal(HyprctlLua.layoutFamily('German'), 'qwertz');
  assert.equal(HyprctlLua.layoutFamily('German (Switzerland)'), 'qwertz');
  assert.equal(HyprctlLua.layoutFamily('French'), 'azerty');
  assert.equal(HyprctlLua.layoutFamily('Belgian'), 'azerty');
  assert.equal(HyprctlLua.layoutFamily('French (BÉPO)'), 'qwerty');
  assert.equal(HyprctlLua.layoutFamily('French (Canada)'), 'qwerty');
  assert.equal(HyprctlLua.layoutFamily('French (Switzerland)'), 'qwertz');
});

test('labelsForCodes handles QWERTZ, AZERTY, ISO < key, and Right Alt / AltGr', () => {
  assert.equal(HyprctlLua.labelsForCodes([29], 'qwerty').Y, true);
  assert.equal(HyprctlLua.labelsForCodes([29], 'qwertz').Z, true);
  assert.equal(HyprctlLua.labelsForCodes([52], 'qwertz').Y, true);
  assert.equal(HyprctlLua.labelsForCodes([24], 'azerty').A, true);
  assert.equal(HyprctlLua.labelsForCodes([38], 'azerty').Q, true);
  assert.equal(HyprctlLua.labelsForCodes([94], 'qwertz')['<'], true);
  assert.equal(HyprctlLua.labelsForCodes([50, 94], 'qwertz')['>'], true);
  const rAltUs = HyprctlLua.labelsForCodes([108], 'qwerty', false);
  assert.equal(rAltUs['⌥'], true);
  assert.equal(rAltUs['R⌥'], true);
  assert.equal(rAltUs['⇨'], undefined);
  const altGr = HyprctlLua.labelsForCodes([108], 'qwertz', true);
  assert.equal(altGr['⇨'], true);
  assert.equal(altGr.ALTGR, true);
  assert.equal(altGr['⌥'], undefined);
});

test('isAltGrKeymap distinguishes English (US) from UK and European AltGr layouts', () => {
  assert.equal(HyprctlLua.isAltGrKeymap('English (US)'), false);
  assert.equal(HyprctlLua.isAltGrKeymap('English (US, altgr-intl)'), true);
  assert.equal(HyprctlLua.isAltGrKeymap('English (US, intl., with dead keys)'), true);
  assert.equal(HyprctlLua.isAltGrKeymap('English (UK)'), true);
  assert.equal(HyprctlLua.isAltGrKeymap('English (UK, extended, Windows)'), true);
  assert.equal(HyprctlLua.isAltGrKeymap('German'), true);
  assert.equal(HyprctlLua.isAltGrKeymap('French'), true);
  assert.equal(HyprctlLua.isAltGrKeymap('Romanian'), true);
  assert.equal(HyprctlLua.isAltGrKeymap('Custom Unknown Layout'), null);
  assert.equal(HyprctlLua.isAltGrKeymap(''), null);
});

test('parseMainKeyboard extracts main keyboard name and active keymap', () => {
  const devices = JSON.stringify({
    keyboards: [
      { name: 'consumer-control', main: false, active_keymap: 'English (US)' },
      { name: 'at-translated-set-2-keyboard', main: true, active_keymap: 'German' },
    ],
  });
  assert.deepEqual(HyprctlLua.parseMainKeyboard(devices), {
    name: 'at-translated-set-2-keyboard',
    keymap: 'German',
  });
  assert.equal(HyprctlLua.parseActiveKeymap(devices), 'German');
  assert.deepEqual(HyprctlLua.parseMainKeyboard('not json'), { name: '', keymap: '' });
});
