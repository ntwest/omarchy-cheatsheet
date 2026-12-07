const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const { buildSections, groupDesktopBindings: group } = require('../lib/ShortcutTransforms.js');
const { displaySections } = require('../lib/DisplayLabels.js');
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
    row('Show time'), row('Toggle top bar'), row('Dock: toggle visibility'),
    row('Toggle scratchpad'), row('Select all'),
    row('Keybindings'), row('Brightness up'), row('Keyboard brightness up'),
  ] }]);
  const placed = Object.fromEntries(groups.flatMap(section =>
    section.shortcuts.map(shortcut => [shortcut.action, (section.tab || 'Desktop') + ': ' + section.title])));
  assert.deepEqual(placed, {
    Transcode: 'Apps: Clipboard and capture', Share: 'Apps: Clipboard and capture',
    'Show time': 'Desktop: Notifications and reminders', 'Toggle top bar': 'Desktop: Bar, menus and look',
    'Dock: toggle visibility': 'Desktop: Bar, menus and look',
    'Toggle scratchpad': 'Desktop: Desktop workspaces', 'Select all': 'Apps: Keys sent to the app',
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

test('window controls, window size, and desktop appearance are separate ordered sections', () => {
  const groups = group([{ shortcuts: [
    row('Toggle window gaps'), row('Swap window up'), row('Expand window down'), row('Close all windows'),
    row('Full screen'), row('Resize window'), row('Toggle window split'), row('Close window'),
    row('Expand window left a lot'), row('Expand window left'), row('Toggle window floating/tiling'),
  ] }]);
  assert.deepEqual(groups.map(g => [g.tab || 'Desktop', g.title, g.shortcuts.map(s => s.action)]), [
    ['Window', 'Window controls', ['Close window', 'Close all windows', 'Full screen', 'Toggle window floating/tiling', 'Toggle window split', 'Swap window up']],
    ['Window', 'Window size', ['Resize window', 'Expand window left', 'Expand window left a lot', 'Expand window down']],
    ['Desktop', 'Bar, menus and look', ['Toggle window gaps']],
  ]);
});

test('stock Omarchy 4.6 default bindings group into standard tabs cleanly', () => {
  const fixturePath = path.join(__dirname, 'fixtures', 'omarchy-default-bindings.json');
  const fixture = JSON.parse(fs.readFileSync(fixturePath, 'utf8'));
  assert.equal(fixture.bindings.length, 179);
  assert.equal(fixture.bindings.filter(b => /^Cheat sheet\b/.test(b.action)).length, 0);

  const grouped = group([{
    shortcuts: fixture.bindings.map((binding, index) => row(binding.action, `SUPER + KEY_${index}`)),
  }]);

  const byTab = {};
  for (const section of grouped) {
    const tab = section.tab || 'Desktop';
    if (!byTab[tab]) byTab[tab] = [];
    byTab[tab].push(section);
  }
  assert.deepEqual(Object.keys(byTab).sort(), ['Apps', 'Desktop', 'System', 'Window']);

  const displayedByTab = {};
  for (const [tab, tabSections] of Object.entries(byTab)) {
    const displayed = displaySections(buildSections(tabSections, { hideXf86Keys: false }));
    assert.ok(displayed.length > 0, `expected non-empty displayed sections for ${tab}`);
    for (const section of displayed) {
      assert.ok(section.title.length > 0);
      assert.ok(section.shortcuts.length > 0);
      for (const entry of section.shortcuts) {
        if (entry.subheader) assert.ok(entry.title.length > 0);
        else assert.ok(entry.action.length > 0);
      }
    }
    displayedByTab[tab] = new Set(
      displayed.flatMap(section => section.shortcuts.filter(s => !s.subheader).map(s => s.action)),
    );
  }

  for (const action of ['Window gaps', 'Theme menu']) {
    assert.ok(displayedByTab.Desktop.has(action), `missing Desktop action: ${action}`);
  }
  for (const action of ['Focus window', 'Close window', 'Close all windows', 'Split direction', 'Full screen', 'Float / tile', 'Resize window']) {
    assert.ok(displayedByTab.Window.has(action), `missing Window action: ${action}`);
  }
  for (const action of ['Terminal', 'Browser', 'File manager', 'Keybindings', 'Copy / cut / paste', 'Select all']) {
    assert.ok(displayedByTab.Apps.has(action), `missing Apps action: ${action}`);
  }
  for (const action of ['Audio', 'Bluetooth']) {
    assert.ok(displayedByTab.System.has(action), `missing System action: ${action}`);
  }
});

test('dictation bindings appear in a Dictation section on Apps only when bound', () => {
  const withDictation = group([{
    shortcuts: [
      row('Toggle dictation', 'ALT + SPACE'),
      row('Start dictation (push-to-talk)', 'ALT + Alt_R'),
      row('Stop dictation (push-to-talk)', 'ALT + Alt_R'),
      row('Audio', 'SUPER + CTRL + A'),
    ],
  }]);
  const dictation = withDictation.find(section => section.title === 'Dictation');
  assert.ok(dictation, 'expected Dictation section when dictation bindings exist');
  assert.equal(dictation.tab, 'Apps');
  assert.deepEqual(
    dictation.shortcuts.map(item => item.action),
    ['Toggle dictation', 'Start dictation (push-to-talk)', 'Stop dictation (push-to-talk)'],
  );

  const withoutDictation = group([{ shortcuts: [row('Audio', 'SUPER + CTRL + A')] }]);
  assert.equal(withoutDictation.find(section => section.title === 'Dictation'), undefined);
});

test('sections and rows order most common actions first while keeping related actions together', () => {
  const sections = group([{
    shortcuts: [
      row('Move window later within group'),
      row('Move active window out of group'),
      row('Next window in group'),
      row('Toggle window grouping'),
      row('YouTube'),
      row('Terminal'),
      row('Apps'),
      row('Share'),
      row('Screenshot'),
      row('Toggle touchpad'),
      row('Volume up'),
      row('Brightness up'),
    ],
  }]);
  const byTitle = Object.fromEntries(sections.map(s => [s.title, s.shortcuts.map(r => r.action)]));
  assert.deepEqual(byTitle['Window groups'], [
    'Toggle window grouping',
    'Move active window out of group',
    'Next window in group',
    'Move window later within group',
  ]);
  assert.deepEqual(byTitle['Apps and shortcut help'], ['Apps', 'Terminal', 'YouTube']);
  assert.deepEqual(byTitle['Clipboard and capture'], ['Screenshot', 'Share']);
  assert.deepEqual(byTitle['Monitors and system'], ['Volume up', 'Toggle touchpad']);
  const titles = sections.map(s => s.title);
  assert.ok(titles.indexOf('Apps and shortcut help') < titles.indexOf('Clipboard and capture'));
  assert.ok(titles.indexOf('Monitors and system') < titles.indexOf('Monitors and zoom'));
});
