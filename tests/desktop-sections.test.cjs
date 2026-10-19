const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const qml = fs.readFileSync(path.join(__dirname, '..', 'CheatSheet.qml'), 'utf8');
const definition = qml.match(/  function groupDesktopBindings\(sections\) \{[\s\S]*?\n  \}/);
assert.ok(definition, 'desktop grouping function is present');
const group = new Function(`${definition[0]}; return groupDesktopBindings;`)();
const row = (action, keys = 'SUPER + TEST') => ({ keys, action });

test('navigation comes first, followed by groups and desktop workspaces', () => {
  const sections = group([{ shortcuts: [
    row('Terminal'), row('Next workspace'), row('Next window in group'),
    row('Focus on left window'), row('Cheat sheet'),
  ] }]);
  assert.deepEqual(sections.map(s => s.title), [
    'Windows: focus', 'Window groups', 'Desktop workspaces', 'Apps and shortcut help',
  ]);
});

test('live key changes survive grouping and unknown actions remain visible', () => {
  const rows = [row('Focus on left window', 'SUPER + H'), row('A new custom command')];
  const result = group([{ shortcuts: rows }]).flatMap(s => s.shortcuts);
  assert.deepEqual(result, rows);
  assert.equal(result[0], rows[0]);
});

test('all rows, including repeated desktop keys, survive multiple input sections', () => {
  const rows = [row('Focus on next window', 'ALT + TAB'),
    row('Reveal active window on top', 'ALT + TAB'), row('Volume up')];
  const result = group([{ shortcuts: rows.slice(0, 1) }, { shortcuts: rows.slice(1) }])
    .flatMap(s => s.shortcuts);
  assert.equal(result.length, rows.length);
  for (const original of rows) assert.ok(result.includes(original));
});

test('empty input produces no empty headings', () => {
  assert.deepEqual(group([]), []);
  assert.deepEqual(group([{ shortcuts: [] }]), []);
});
