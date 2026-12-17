const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const { groupDesktopBindings, buildSections, flattenSections } = require('../lib/ShortcutTransforms.js');
const render = (input, expanded) => {
  const sections = buildSections(groupDesktopBindings(input), { allChords: expanded, ungrouped: expanded, hideXf86Keys: true });
  return { vertical: flattenSections(sections).filter(row => !row.header).map(({keys, action}) => ({keys, action})),
    horizontal: sections.flatMap(section => section.shortcuts) };
};
const input = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'desktop-bindings.json'), 'utf8'));
const row = (action, keys) => ({ action, keys });

test('Desktop collapses live workspace, group, and bar number families with digit ranges', () => {
  const { horizontal } = render(input, false);
  for (const expected of [
    row('Switch to workspace 1–9, 0 (10)', 'SUPER + (1–9/0)'),
    row('Move window to workspace 1–9, 0 (10)', 'SUPER + SHIFT + (1–9/0)'),
    row('Move window silently to workspace 1–9, 0 (10)', 'SUPER + ALT + SHIFT + (1–9/0)'),
    row('Switch to group window 1–5', 'SUPER + ALT + 1–5'),
    row('Bar panel 1–9', 'SUPER + CTRL + 1–9'),
  ]) assert.deepEqual(horizontal.find(item => item.action === expected.action), expected);
  assert.equal(horizontal.some(item => item.action === 'Switch to workspace 10'), false);
});

test('Desktop collapses complete directional and previous/next families in both layouts', () => {
  const { vertical, horizontal } = render(input, false);
  for (const action of ['Focus window', 'Swap window', 'Resize window by 20 pixels',
    'Move window into neighboring group', 'Move workspace to monitor',
    'Previous / next window in workspace', 'Previous / next window in group', 'Focus grouped window left / right',
    'Scroll active workspace', 'Previous / next space', 'Previous / next monitor']) {
    assert.ok(horizontal.some(row => row.action === action), action);
    assert.ok(vertical.some(row => row.action === action), `${action} in right rail`);
  }
});

test('Desktop collapses size adjustments without dropping their distinct step modifiers', () => {
  const { horizontal } = render(input, false);
  for (const suffix of ['', ' a little', ' a lot']) {
    assert.ok(horizontal.some(row => row.action === 'Window width' + suffix));
    assert.ok(horizontal.some(row => row.action === 'Window height' + suffix));
  }
  assert.deepEqual(horizontal.find(row => row.action === 'Window width a little'),
    row('Window width a little', 'SUPER + ALT + (MINUS/EQUAL)'));
  // Omarchy lists height as Expand (=) before Shrink (-); the pair still reads decrease first.
  assert.deepEqual(horizontal.find(row => row.action === 'Window height a lot'),
    row('Window height a lot', 'SUPER + CTRL + SHIFT + (MINUS/EQUAL)'));
});

test('expanded Desktop retains every non-media action and every ordinary alternative', () => {
  const { horizontal } = render(input, true);
  for (const section of input) for (const original of section.shortcuts) {
    const ordinary = original.keys.split(/\s+\/\s+/).filter(key => !/\bXF86[A-Za-z0-9_]+\b/i.test(key));
    // The panel's own commands box lists the cheat sheet's bindings.
    if (!ordinary.length || /^Cheat sheet\b/.test(original.action)) continue;
    const restored = horizontal.find(row => row.action === original.action);
    assert.ok(restored, original.action);
    for (const key of ordinary) assert.ok(restored.keys.split(/\s+\/\s+/).includes(key), `${original.action}: ${key}`);
  }
});

test('partial or differently rebound number families stay explicit', () => {
  const custom = [{ shortcuts: [row('Bar panel 1', 'SUPER CTRL + 1'), row('Bar panel 2', 'ALT + Q')] }];
  assert.deepEqual(render(custom, false).horizontal, [row('Bar panel 1', 'SUPER + CTRL + 1'), row('Bar panel 2', 'ALT + Q')]);
});

test('Desktop keeps compact clipboard, monitor, zoom, width, and notification families', () => {
  const { horizontal } = render(input, false);
  for (const action of ['Universal copy / cut / paste', 'Monitor scaling down', 'Monitor scaling up',
    'Smaller / larger webcam overlay', 'Zoom out / in', 'Save / restore window width',
    'Dismiss last / all notifications']) assert.ok(horizontal.some(row => row.action === action), action);
  const downAt = horizontal.findIndex(row => row.action === 'Monitor scaling down');
  assert.deepEqual(horizontal[downAt], row('Monitor scaling down', 'SUPER + ALT + SLASH'));
  assert.deepEqual(horizontal[downAt + 1], row('Monitor scaling up', 'SUPER + SLASH'));
});
