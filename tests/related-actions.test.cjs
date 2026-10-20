const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const qml = fs.readFileSync(path.join(__dirname, '..', 'CheatSheet.qml'), 'utf8');
const definition = qml.match(/  function combineRelatedShortcuts\(shortcuts, expanded\) \{[\s\S]*?\n  \}/);
assert.ok(definition);
const combine = new Function(`${definition[0]}; return combineRelatedShortcuts;`)();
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
test('partial groups remain separate and expanded options preserve full detail', () => {
  const input = [row('New tab', 'Ctrl + Alt + T'), row('Close tab', 'Ctrl + Alt + W')];
  assert.deepEqual(combine(input, false), input);
  assert.equal(combine(input, true), input);
});
test('unrelated modifiers are not dropped', () => {
  assert.deepEqual(combine([row('Split right', 'Ctrl + Alt + Enter'), row('Split down', 'Super + Enter')], false), [row('Split right / down', 'Ctrl + Alt + Enter / Super + Enter')]);
});

test('all four pane focus directions collapse to Arrows', () => {
  const input = ['Left', 'Down', 'Up', 'Right'].map(direction => row('Focus pane ' + direction.toLowerCase(), 'Ctrl + Alt + ' + direction));
  assert.deepEqual(combine(input, false), [row('Focus pane', 'Ctrl + Alt + Arrows')]);
});

test('desktop modifier notation supports four-arrow shorthand', () => {
  const actions = ['Focus on left window', 'Focus on below window', 'Focus on above window', 'Focus on right window'];
  const input = ['LEFT', 'DOWN', 'UP', 'RIGHT'].map((key, i) => row(actions[i], 'SUPER + ' + key));
  assert.deepEqual(combine(input, false), [row('Focus window', 'SUPER + Arrows')]);
});
test('complete desktop number sets use digit ranges and preserve workspace ten', () => {
  const input = Array.from({length: 9}, (_, i) => row('Move window to workspace ' + (i + 1), 'SUPER SHIFT + ' + (i + 1)));
  input.push(row('Move window to workspace 10', 'SUPER SHIFT + 0'));
  assert.deepEqual(combine(input, false), [row('Move window to workspace 1–9', 'SUPER + SHIFT + 1–9'), row('Move window to workspace 10', 'SUPER + SHIFT + 0')]);
  assert.equal(combine(input.slice(1), false).length, 9);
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
