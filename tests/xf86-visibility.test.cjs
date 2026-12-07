const assert = require('node:assert/strict');
const test = require('node:test');

const { visibleShortcuts } = require('../lib/ShortcutTransforms.js');
const filter = hidden => rows => visibleShortcuts(rows, hidden);

test('tower hides dedicated XF86 rows, including modified media keys', () => {
  const rows = [
    { keys: 'XF86Copy', action: 'Copy' },
    { keys: 'SHIFT ALT + XF86AudioPlay', action: 'Previous track' },
    { keys: 'SUPER + F', action: 'Full screen' },
  ];
  assert.deepEqual(filter(true)(rows), [rows[2]]);
});

test('mixed clipboard alternatives retain ordinary keys and their action', () => {
  const footClipboard = [
    {
      keys: 'Ctrl + Insert / Ctrl + Shift + C / XF86Copy',
      equivalentKeys: true,
      action: 'Copy selection to clipboard',
    },
    {
      keys: 'Shift + Insert / Ctrl + Shift + V / XF86Paste',
      equivalentKeys: true,
      action: 'Paste from clipboard',
    },
  ];
  const rows = filter(true)(footClipboard);
  assert.equal(rows.length, 2);
  assert.equal(rows[0].keys, 'Ctrl + Insert / Ctrl + Shift + C');
  assert.equal(rows[1].keys, 'Shift + Insert / Ctrl + Shift + V');
  assert.equal(rows[0].action, footClipboard[0].action);
});

test('laptop/default policy preserves every shortcut without mutation', () => {
  const rows = [{ keys: 'XF86MonBrightnessUp', action: 'Brightness up' }];
  assert.equal(filter(false)(rows), rows);
  filter(true)(rows);
  assert.equal(rows[0].keys, 'XF86MonBrightnessUp');
});
