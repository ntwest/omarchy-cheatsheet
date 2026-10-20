const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const qml = fs.readFileSync(path.join(__dirname, '..', 'CheatSheet.qml'), 'utf8');
const definition = qml.match(/  function preferredShortcuts\(shortcuts, expanded\) \{[\s\S]*?\n  \}/);
assert.ok(definition);
const select = new Function(`${definition[0]}; return preferredShortcuts;`)();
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
test('multiple direct alternatives and prefix-only alternatives remain available', () => {
  const rows = [
    { keys: 'Prefix then X / Ctrl + Alt + W / Ctrl + W', action: 'Close' },
    { keys: 'Ctrl + Space then Ctrl + Left / Ctrl + Space then Ctrl + Right', action: 'Resize' },
  ];
  assert.equal(select(rows, false)[0].keys, 'Ctrl + Alt + W / Ctrl + W');
  assert.deepEqual(select(rows, false)[1], rows[1]);
});
