const assert = require('node:assert/strict');
const test = require('node:test');
const HyprctlLua = require('../HyprctlLua.js');

const path = '/home/test/.config/omarchy/plugins/ntw.cheatsheet/HeldKeys.lua';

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

test('poll command for the batch has no slash, so Hyprland reads no flags', () => {
  const command = 'repl ' + HyprctlLua.pollExpression(path);
  assert.doesNotMatch(command, /[/;]/);
  assert.match(command, /dofile\("\\047home\\047test\\047/);
  assert.match(command, /\)\)\.poll\(\)$/);
});
