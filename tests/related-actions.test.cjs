const assert = require('node:assert/strict');
const test = require('node:test');
const { combineRelatedShortcuts: combine } = require('../lib/ShortcutTransforms.js');
const row = (action, keys) => ({ action, keys });
test('creation actions share modifiers and preserve action order despite source order', () => {
  const input = [row('Close tab', 'Ctrl + Alt + W'), row('Other', 'Q'), row('New tab', 'Ctrl + Alt + T'), row('Rename tab', 'Ctrl + Alt + R')];
  assert.deepEqual(combine(input, false), [row('New / rename / close tab', 'Ctrl + Alt + (T/R/W)'), input[1]]);
  assert.equal(input.length, 4);
});
test('previous/next keeps Shift on previous and leaves unknown actions alone', () => {
  const input = [row('Next tab', 'Ctrl + Alt + Tab'), row('Previous tab', 'Ctrl + Alt + Shift + Tab'), row('Close pane', 'Ctrl + Alt + X')];
  assert.deepEqual(combine(input, false), [row('Previous / next tab', 'Ctrl + Alt + (Shift + Tab/Tab)'), input[2]]);
});
test('partial groups remain separate and ungrouped options preserve full detail', () => {
  const input = [row('New tab', 'Ctrl + Alt + T'), row('Close tab', 'Ctrl + Alt + W')];
  assert.deepEqual(combine(input, false), input);
  assert.equal(combine(input, true), input);
});
test('unrelated modifiers are not dropped', () => {
  assert.deepEqual(combine([row('Split right', 'Ctrl + Alt + Enter'), row('Split down', 'Super + Enter')], false), [row('Split right / down', 'Ctrl + Alt + Enter / Super + Enter')]);
});

test('all four pane focus directions use explicit arrow choices', () => {
  const input = ['Left', 'Down', 'Up', 'Right'].map(direction => row('Focus pane ' + direction.toLowerCase(), 'Ctrl + Alt + ' + direction));
  assert.deepEqual(combine(input, false), [row('Focus pane', 'Ctrl + Alt + (Left/Right/Up/Down)')]);
});

test('move to a monitor lists the four arrows left, right, up, down', () => {
  const directions = ['left', 'down', 'up', 'right'];
  const workspace = directions.map(direction => row('Move workspace to ' + direction + ' monitor', 'SUPER SHIFT ALT + ' + direction.toUpperCase()));
  const windowMove = directions.map(direction => row('Move window to ' + direction + ' monitor', 'SUPER SHIFT CTRL + ' + direction.toUpperCase()));
  assert.deepEqual(combine(workspace, false), [row('Move workspace to monitor', 'SUPER + ALT + SHIFT + (Left/Right/Up/Down)')]);
  assert.deepEqual(combine(windowMove, false), [row('Move window to monitor', 'SUPER + CTRL + SHIFT + (Left/Right/Up/Down)')]);
});

test('monitor scale stays two chords because only scale down uses Alt', () => {
  const input = [
    row('Lock system', 'SUPER + CTRL + L'),
    row('Monitor scaling up', 'SUPER + SLASH'),
    row('Audio', 'SUPER + CTRL + A'),
    row('Monitor scaling down', 'SUPER ALT + SLASH')
  ];
  assert.deepEqual(combine(input, false), [
    row('Lock system', 'SUPER + CTRL + L'),
    row('Monitor scaling down', 'SUPER + ALT + SLASH'),
    row('Monitor scaling up', 'SUPER + SLASH'),
    row('Audio', 'SUPER + CTRL + A')
  ]);
});

test('desktop modifier notation uses explicit four-arrow choices', () => {
  const actions = ['Focus on left window', 'Focus on below window', 'Focus on above window', 'Focus on right window'];
  const input = ['LEFT', 'DOWN', 'UP', 'RIGHT'].map((key, i) => row(actions[i], 'SUPER + ' + key));
  assert.deepEqual(combine(input, false), [row('Focus window', 'SUPER + (Left/Right/Up/Down)')]);
});
test('complete desktop number sets use digit ranges, and key 0 for workspace ten joins them', () => {
  const input = Array.from({length: 9}, (_, i) => row('Move window to workspace ' + (i + 1), 'SUPER SHIFT + ' + (i + 1)));
  input.push(row('Move window to workspace 10', 'SUPER SHIFT + 0'));
  assert.deepEqual(combine(input, false), [row('Move window to workspace 1–9, 0 (10)', 'SUPER + SHIFT + (1–9/0)')]);
  assert.equal(combine(input.slice(1), false).length, 9);
  // Workspace ten on a different key stays its own row.
  const rebound = input.slice(0, 9).concat(row('Move window to workspace 10', 'SUPER ALT + 0'));
  assert.deepEqual(combine(rebound, false), [row('Move window to workspace 1–9', 'SUPER + SHIFT + 1–9'), row('Move window to workspace 10', 'SUPER + ALT + 0')]);
});
test('tab ranges use digit ranges with explicit bounds', () => {
  assert.deepEqual(combine([row('Select tab by position', 'Ctrl + Alt + 1..9')], false), [row('Select tab by position (1–9)', 'Ctrl + Alt + 1–9')]);
});

test('collapsing actions with alternate bindings shares only modifiers common to every alternative', () => {
  const input = [
    row('Previous tab', 'Ctrl + Alt + Left / Ctrl + Shift + Tab'),
    row('Next tab', 'Ctrl + Alt + Right / Ctrl + Tab'),
  ];
  assert.deepEqual(combine(input, false), [row('Previous / next tab', 'Ctrl + (Alt + Left/Shift + Tab/Alt + Right/Tab)')]);
});

test('push-to-talk dictation start and stop pair collapses into a Hold chord', () => {
  const input = [
    row('Toggle dictation', 'ALT + SPACE'),
    row('Start dictation (push-to-talk)', 'ALT + Alt_R'),
    row('Stop dictation (push-to-talk)', 'ALT + Alt_R'),
  ];
  assert.deepEqual(combine(input, false), [
    row('Toggle dictation', 'ALT + SPACE'),
    row('Dictation (push-to-talk)', 'Hold ALT + Alt_R'),
  ]);
});

test('media, volume, brightness, and touchpad hardware keys group into compact rows', () => {
  const input = [
    row('Volume up', 'XF86AudioRaiseVolume'),
    row('Volume down', 'XF86AudioLowerVolume'),
    row('Mute', 'XF86AudioMute'),
    row('Volume down precise', 'ALT + XF86AudioLowerVolume'),
    row('Volume up precise', 'ALT + XF86AudioRaiseVolume'),
    row('Play', 'XF86AudioPlay'),
    row('Pause', 'XF86AudioPause'),
    row('Previous track', 'XF86AudioPrev'),
    row('Next track', 'XF86AudioNext'),
    row('Brightness down', 'XF86MonBrightnessDown'),
    row('Brightness up', 'XF86MonBrightnessUp'),
    row('Keyboard brightness down', 'XF86KbdBrightnessDown'),
    row('Keyboard brightness up', 'XF86KbdBrightnessUp'),
    row('Disable touchpad', 'XF86TouchpadOff'),
    row('Enable touchpad', 'XF86TouchpadOn'),
    row('Toggle touchpad', 'XF86TouchpadToggle'),
  ];
  assert.deepEqual(combine(input, false), [
    row('Volume down / up / mute', 'XF86AudioLowerVolume / XF86AudioRaiseVolume / XF86AudioMute'),
    row('Volume down / up precise', 'ALT + (XF86AudioLowerVolume/XF86AudioRaiseVolume)'),
    row('Play / pause', 'XF86AudioPlay / XF86AudioPause'),
    row('Previous / next track', 'XF86AudioPrev / XF86AudioNext'),
    row('Brightness down / up', 'XF86MonBrightnessDown / XF86MonBrightnessUp'),
    row('Keyboard brightness down / up', 'XF86KbdBrightnessDown / XF86KbdBrightnessUp'),
    row('Touchpad off / on / toggle', 'XF86TouchpadOff / XF86TouchpadOn / XF86TouchpadToggle'),
  ]);
});

test('workspace layout, input language, scratchpad/Quake toggles, and window destinations group into compact rows', () => {
  const input = [
    row('Cycle workspace layout', 'SUPER + L'),
    row('Cycle workspace layout back', 'SUPER ALT + L'),
    row('Switch input language', 'SUPER + I'),
    row('Switch input language back', 'SUPER SHIFT + I'),
    row('Toggle scratchpad', 'SUPER + S'),
    row('Toggle Quake console', 'SUPER + ~'),
    row('Minimize window to the dock', 'SUPER + M'),
    row('Move window to scratchpad', 'SUPER ALT + S'),
    row('Move window to Quake console', 'SUPER SHIFT + ~'),
  ];
  assert.deepEqual(combine(input, false), [
    row('Cycle workspace layout / back', 'SUPER + (L/ALT + L)'),
    row('Switch input language / back', 'SUPER + (I/SHIFT + I)'),
    row('Toggle scratchpad / Quake console', 'SUPER + (S/~)'),
    row('Move window to dock / scratchpad / Quake', 'SUPER + (M/ALT + S/SHIFT + ~)'),
  ]);
});
