const assert = require('node:assert/strict');
const test = require('node:test');

const { groupDesktopBindings: group } = require('../ShortcutTransforms.js');
const row = (action, keys = 'SUPER + TEST') => ({ keys, action });

test('navigation comes first, followed by desktop workspaces and groups', () => {
  const sections = group([{ shortcuts: [
    row('Terminal'), row('Next workspace'), row('Next window in group'),
    row('Focus on left window'), row('Cheat sheet'),
  ] }]);
  assert.deepEqual(sections.map(s => s.title), [
    'Windows: focus', 'Desktop workspaces', 'Window groups', 'Apps and shortcut help',
  ]);
});

test('cheat sheet bindings are left to the commands box and tools sit with apps', () => {
  const groups = group([{ shortcuts: [
    row('Cheat sheet'), row('Cheat sheet: next tab'), row('Transcode'), row('Share'),
    row('Show time'), row('Toggle top bar'), row('Toggle scratchpad'), row('Select all'),
    row('Keybindings'), row('Brightness up'), row('Keyboard brightness up'),
  ] }]);
  const placed = Object.fromEntries(groups.flatMap(section =>
    section.shortcuts.map(shortcut => [shortcut.action, (section.tab || 'Desktop') + ': ' + section.title])));
  assert.deepEqual(placed, {
    Transcode: 'Apps: Clipboard and capture', Share: 'Apps: Clipboard and capture',
    'Show time': 'System: Notifications and reminders', 'Toggle top bar': 'System: Bar, menus and look',
    'Toggle scratchpad': 'Desktop: Window layout', 'Select all': 'System: Keys sent to the app',
    Keybindings: 'Apps: Shortcut help', 'Brightness up': 'System: Monitors and zoom',
    'Keyboard brightness up': 'System: Monitors and system',
  });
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

test('nested app launchers and hardware controls have separate global tabs', () => {
  const groups = group([{ shortcuts: [
    row('Calculator'), row('Apps'), row('Bluetooth'), row('Network'), row('Hardware menu'),
    row('Move window to left monitor'), row('A new custom command'),
  ] }]);
  const tabs = Object.fromEntries(groups.flatMap(section =>
    section.shortcuts.map(shortcut => [shortcut.action, section.tab || 'Desktop'])));
  assert.deepEqual(tabs, {
    Calculator: 'Apps', Apps: 'Apps', Bluetooth: 'System', Network: 'System',
    'Hardware menu': 'System', 'Move window to left monitor': 'Window',
    'A new custom command': 'Desktop',
  });
});

test('window controls, window size, and general layout are separate ordered sections', () => {
  const groups = group([{ shortcuts: [
    row('Toggle window gaps'), row('Swap window up'), row('Expand window down'), row('Close all windows'),
    row('Full screen'), row('Resize window'), row('Toggle window split'), row('Close window'),
    row('Expand window left a lot'), row('Expand window left'), row('Toggle window floating/tiling'),
  ] }]);
  assert.deepEqual(groups.map(g => [g.title, g.shortcuts.map(s => s.action)]), [
    ['Window controls', ['Close window', 'Full screen', 'Toggle window floating/tiling', 'Swap window up']],
    ['Window size', ['Resize window', 'Expand window left', 'Expand window left a lot', 'Expand window down']],
    ['Window layout', ['Toggle window split', 'Toggle window gaps', 'Close all windows']],
  ]);
});
