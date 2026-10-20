const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const qml = fs.readFileSync(path.join(__dirname, '..', 'CheatSheet.qml'), 'utf8');
const names = ['groupDesktopBindings', 'visibleShortcuts', 'compactShortcuts', 'preferredShortcuts', 'combineRelatedShortcuts', 'rebuild'];
const definitions = names.map(name => {
  const match = qml.match(new RegExp(`  function ${name}\\([^)]*\\) \\{[\\s\\S]*?\\n  \\}`));
  assert.ok(match, name);
  return match[0];
}).join('\n');
const render = new Function('input', 'extraOptionsExpanded', `
  const showingApp = false, app = null, hideXf86Keys = true;
  const rowsModel = { rows: [], clear() { this.rows = []; }, append(row) { this.rows.push(row); } };
  let horizontalSections = [];
  ${definitions}
  const hyprSections = groupDesktopBindings(input);
  rebuild();
  return { vertical: rowsModel.rows.filter(row => !row.header), horizontal: horizontalSections.flatMap(section => section.shortcuts) };
`);
const input = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'desktop-bindings.json'), 'utf8'));
const row = (action, keys) => ({ action, keys });

test('Desktop collapses live workspace, group, and bar number families with digit ranges', () => {
  const { horizontal } = render(input, false);
  for (const expected of [
    row('Switch to workspace 1–9', 'SUPER + 1–9'),
    row('Move window to workspace 1–9', 'SUPER + SHIFT + 1–9'),
    row('Move window silently to workspace 1–9', 'SUPER + SHIFT + ALT + 1–9'),
    row('Switch to group window 1–5', 'SUPER + ALT + 1–5'),
    row('Bar panel 1–9', 'SUPER + CTRL + 1–9'),
  ]) assert.deepEqual(horizontal.find(item => item.action === expected.action), expected);
  assert.ok(horizontal.some(item => item.action === 'Switch to workspace 10' && /0$/.test(item.keys)));
});

test('Desktop collapses complete directional and previous/next families in both layouts', () => {
  const { vertical, horizontal } = render(input, false);
  for (const action of ['Focus window', 'Swap window', 'Resize window by 20 pixels',
    'Move window into neighboring group', 'Move workspace to monitor',
    'Previous / next window in workspace', 'Previous / next window in group',
    'Scroll active workspace', 'Previous / next space', 'Previous / next monitor']) {
    assert.ok(horizontal.some(row => row.action === action), action);
    assert.ok(vertical.some(row => row.action === action), `${action} in right rail`);
  }
});

test('Desktop collapses size adjustments without dropping their distinct step modifiers', () => {
  const { horizontal } = render(input, false);
  for (const suffix of ['', ' a little', ' a lot']) {
    assert.ok(horizontal.some(row => row.action === 'Expand / shrink window horizontally' + suffix));
    assert.ok(horizontal.some(row => row.action === 'Expand / shrink window vertically' + suffix));
  }
  assert.deepEqual(horizontal.find(row => row.action === 'Expand / shrink window horizontally a little'),
    row('Expand / shrink window horizontally a little', 'SUPER + ALT + (MINUS/EQUAL)'));
});

test('expanded Desktop retains every non-media action and every ordinary alternative', () => {
  const { horizontal } = render(input, true);
  for (const section of input) for (const original of section.shortcuts) {
    const ordinary = original.keys.split(/\s+\/\s+/).filter(key => !/\bXF86[A-Za-z0-9_]+\b/i.test(key));
    if (!ordinary.length) continue;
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
  for (const action of ['Universal copy / cut / paste', 'Monitor scaling down / up',
    'Smaller / larger webcam overlay', 'Zoom out / in', 'Save / restore window width',
    'Dismiss last / all notifications']) assert.ok(horizontal.some(row => row.action === action), action);
});
