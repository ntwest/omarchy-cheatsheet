const assert = require('node:assert/strict');
const test = require('node:test');
const { preferredShortcuts: select } = require('../lib/ShortcutTransforms.js');
test('direct bindings replace prefix alternatives without losing prefix-only actions', () => {
  const rows = [
    { keys: 'Ctrl + Space then C / Ctrl + Alt + T', action: 'New tab' },
    { keys: 'Ctrl + Space then X', action: 'Close pane' },
    { keys: 'Ctrl + B then n / Ctrl + Alt + Tab', action: 'Next tab' },
  ];
  assert.deepEqual(select(rows, false), [
    { keys: 'Ctrl + Alt + T', action: 'New tab' }, rows[1],
    { keys: 'Ctrl + Alt + Tab', action: 'Next tab' },
  ]);
  assert.equal(select(rows, true), rows);
  assert.match(rows[0].keys, /then C/);
});
test('most common chord keeps the first direct chord and leaves arrow families whole', () => {
  const rows = [
    { keys: 'Prefix then X / Ctrl + Alt + W / Ctrl + W', action: 'Close' },
    { keys: 'Ctrl + Space then Ctrl + Left / Ctrl + Space then Ctrl + Right', action: 'Resize' },
  ];
  assert.equal(select(rows, false)[0].keys, 'Ctrl + Alt + W');
  assert.deepEqual(select(rows, false)[1], rows[1]);
  assert.equal(select(rows, true), rows);
});
test('most common chord prefers keyboard over the wheel and named keys over bare letters', () => {
  const rows = [
    { keys: 'SUPER ALT + mouse_down / SUPER ALT + TAB', action: 'Next window in group' },
    { keys: 'k / Space', action: 'Play or pause' },
    { keys: 'h / Left', action: 'Pan left' },
    { keys: 'SUPER + W / SUPER + Q', action: 'Close window' },
  ];
  assert.deepEqual(select(rows, false).map(row => row.keys),
    ['SUPER ALT + TAB', 'Space', 'Left', 'SUPER + W']);
});
test('an action named as a pair keeps one key per action', () => {
  const rows = [
    { keys: '← / →', action: 'Previous / next slide' },
    { keys: 'Ctrl + B then n / Ctrl + Shift + Z / X', action: 'Previous / next prompt' },
  ];
  assert.deepEqual(select(rows, false).map(row => row.keys), ['← / →', 'Ctrl + Shift + Z / X']);
});
