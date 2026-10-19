const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const qml = fs.readFileSync(path.join(__dirname, '..', 'CheatSheet.qml'), 'utf8');
const definition = qml.match(/  function visibleShortcuts\(shortcuts\) \{[\s\S]*?\n  \}/);
assert.ok(definition);
const filter = hidden => new Function('hideXf86Keys', `${definition[0]}; return visibleShortcuts;`)(hidden);

test('tower hides dedicated XF86 rows, including modified media keys', () => {
  const rows = [
    { keys: 'XF86Copy', action: 'Copy' },
    { keys: 'SHIFT ALT + XF86AudioPlay', action: 'Previous track' },
    { keys: 'SUPER + F', action: 'Full screen' },
  ];
  assert.deepEqual(filter(true)(rows), [rows[2]]);
});

test('mixed clipboard alternatives retain ordinary keys and their action', () => {
  const foot = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'shortcuts', 'app_foot.json')));
  const rows = filter(true)(foot.sections[0].shortcuts);
  assert.equal(rows.length, 2);
  assert.equal(rows[0].keys, 'Ctrl + Insert / Ctrl + Shift + C');
  assert.equal(rows[1].keys, 'Shift + Insert / Ctrl + Shift + V');
  assert.equal(rows[0].action, foot.sections[0].shortcuts[0].action);
});

test('laptop/default policy preserves every shortcut without mutation', () => {
  const rows = [{ keys: 'XF86MonBrightnessUp', action: 'Brightness up' }];
  assert.equal(filter(false)(rows), rows);
  filter(true)(rows);
  assert.equal(rows[0].keys, 'XF86MonBrightnessUp');
});
