// Search matches raw rows by key words and text words, then ranks them.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const Search = require('../lib/Search.js');
const { groupDesktopBindings, buildSections, compactKeys } = require('../lib/ShortcutTransforms.js');
const { displayAction, displaySections, subgroupFor } = require('../lib/DisplayLabels.js');

const fixture = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'desktop-bindings.json'), 'utf8'));
const desktopRows = groupDesktopBindings(fixture).flatMap(group =>
  Search.rows([group], group.tab || 'Desktop', '', displayAction, subgroupFor));
const find = (query, rows, words) => Search.search(query, rows, words, compactKeys);
const actions = sections => sections.flatMap(section => section.shortcuts.map(shortcut => shortcut.action));
const row = (action, keys, extra) => Object.assign({ tab: 'Test', section: 'Things', subgroup: '', label: action,
  action, keys, appKey: '', shortcut: { action, keys } }, extra || {});

test('modifier words and a single letter match the keys of one chord', () => {
  // A chord with more modifiers, such as Super+Alt+Shift+F, also matches.
  const expected = actions(find('super alt f', desktopRows, {}));
  assert.ok(expected.includes('Full width'), expected.join(', '));
  assert.ok(!expected.includes('Full screen') && !expected.includes('Tiled full screen'), expected.join(', '));
  assert.deepEqual(actions(find('f ❖ ⌥', desktopRows, {})), expected);
});

test('a key-only query keeps the sheet order', () => {
  const rows = [row('Tiled full screen', 'SUPER CTRL + F'), row('Full screen', 'SUPER + F'), row('Other', 'SUPER + G')];
  assert.deepEqual(actions(find('super f', rows, {})), ['Tiled full screen', 'Full screen']);
});

test('a key word never matches label text', () => {
  const rows = [row('Next tab', 'Ctrl + PageDown'), row('Cycle', 'Ctrl + Tab')];
  assert.deepEqual(actions(find('tab', rows, {})), ['Cycle']);
  assert.deepEqual(actions(find('ctrl', rows, {})), ['Next tab', 'Cycle']);
});

test('a single letter in a phrase without modifiers is a text word', () => {
  const rows = [row('Toggle transparency on a window', 'SUPER + BACKSPACE')];
  assert.deepEqual(actions(find('toggle transparency on a window', rows, {})), ['Toggle transparency on a window']);
});

test('text words match the display label and the full action text', () => {
  assert.deepEqual(actions(find('transparency', desktopRows, {})), ['Toggle window transparency']);
  assert.ok(actions(find('trans', desktopRows, {})).includes('Toggle window transparency'));
  assert.deepEqual(actions(find('toggle window transparency', desktopRows, {})), ['Toggle window transparency']);
});

test('wheel matches the named keys WheelUp and WheelDown', () => {
  const found = actions(find('wheel', desktopRows, {}));
  for (const action of ['Scroll active workspace forward', 'Scroll active workspace backward',
    'Next window in group', 'Previous window in group'])
    assert.ok(found.includes(action), action);
});

test('every chord of a row can match, and key words must share one chord', () => {
  const rows = [row('Copy', 'Ctrl + Insert / Ctrl + Shift + C / XF86Copy')];
  assert.deepEqual(actions(find('ctrl shift c', rows, {})), ['Copy']);
  assert.deepEqual(actions(find('ctrl ins', rows, {})), ['Copy']);
  assert.deepEqual(actions(find('alt c', rows, {})), []);
  assert.deepEqual(actions(find('shift ins', rows, {})), [], 'with a modifier, a key name must share its chord');
  assert.deepEqual(actions(find('ins', rows, {})), ['Copy'], 'alone, a key name may be in any chord');
});

test('rows rank by their weakest word inside a section', () => {
  const rows = [row('Tiled full screen', 'A'), row('Full screen', 'B'), row('Carefully', 'C')];
  assert.deepEqual(actions(find('full', rows, {})), ['Full screen', 'Tiled full screen', 'Carefully']);
  assert.deepEqual(actions(find('full tiled', rows, {})), ['Tiled full screen']);
  // Both rows rank by "screen", which starts a later word, so sheet order holds.
  assert.deepEqual(actions(find('screen full', rows, {})), ['Tiled full screen', 'Full screen']);
});

test('a section matched only by section names or search words moves to the end as related', () => {
  const words = { 'Full screen': ['maximize'], 'Test|Move cursor down': ['south'] };
  const rows = [row('Full screen', 'SUPER + F', { section: 'Window controls' }),
    row('Move cursor down', 'J', { appKey: 'Test', tab: 'Yazi' }), row('Maximize', 'M')];
  const sections = find('maximize', rows, words);
  assert.deepEqual(sections.map(section => [section.title, section.related]), [['Things', false], ['Window controls', true]]);
  assert.deepEqual(actions(sections), ['Maximize', 'Full screen']);
  assert.deepEqual(actions(find('south', rows, words)), ['Move cursor down']);
  assert.equal(find('south', rows, words)[0].appKey, 'Test', 'a section carries its app key');
  assert.deepEqual(find('controls', rows, words).map(section => section.related), [true]);
});

test('a search-words match stays in a section that has better matches, ranked last', () => {
  const words = { 'Grow': ['bigger'] };
  const rows = [row('Grow', 'A'), row('Bigger font', 'B')];
  const sections = find('bigger', rows, words);
  assert.deepEqual(sections.map(section => [section.title, section.related]), [['Things', false]]);
  assert.deepEqual(actions(sections), ['Bigger font', 'Grow']);
});

test('results keep tab and section order', () => {
  const rows = [row('Alpha one', 'A', { tab: 'Desktop', section: 'First' }), row('Alpha two', 'B', { tab: 'System', section: 'Second' }),
    row('Alpha three', 'C', { tab: 'Desktop', section: 'First' })];
  const sections = find('alpha', rows, {});
  assert.deepEqual(sections.map(section => [section.tab, section.title, section.shortcuts.length]), [['Desktop', 'First', 2], ['System', 'Second', 1]]);
});

test('results always order by tab order even when a later tab has a stronger tier match', () => {
  const rows = [
    row('Toggle sidebar panel', 'Ctrl + B', { tab: 'Antigravity', section: 'View' }),
    row('Sidebar', 'SUPER + B', { tab: 'Desktop', section: 'Window' }),
    row('Sidebar settings', 'SUPER + S', { tab: 'System', section: 'System' }),
  ];
  const sections = find('sidebar', rows, {});
  assert.deepEqual(sections.map(section => section.tab), ['Antigravity', 'Desktop', 'System']);
});

test('an empty query finds nothing, and key words are reported', () => {
  assert.deepEqual(find('   ', desktopRows, {}), []);
  assert.equal(Search.hasKeyWords('super f'), true);
  assert.equal(Search.hasKeyWords('full screen'), false);
});

test('results merge and keep subgroup frames like a tab does', () => {
  const sections = find('workspace', desktopRows, {});
  const built = displaySections(buildSections(sections, { hideXf86Keys: true }));
  const window = built.find(section => section.title === 'Window');
  assert.ok(window, built.map(section => section.title).join(', '));
  assert.ok(window.shortcuts.some(shortcut => shortcut.subheader && shortcut.title === 'Move to Workspace'));
  assert.ok(window.shortcuts.some(shortcut => shortcut.action === 'Follow: 1–9, 0 (10)'));
});

test('a chord typed with + matches like one typed with spaces', () => {
  for (const query of ['super + f', 'super+f', 'SUPER+F'])
    assert.ok(actions(find(query, desktopRows, {})).includes('Full screen'), query);
  assert.deepEqual(actions(find('+', [row('Zoom in', 'Ctrl + PLUS'), row('Other', 'Ctrl + A')], {})), ['Zoom in']);
});

test('a bare key after " / " shares the first chord\'s modifiers or prefix', () => {
  const rows = [row('Redo', 'Ctrl + Shift + Z / X'), row('Close tab', 'Ctrl + Space then c / k / r'),
    row('Go to tab', 'Alt + 1–9'), row('Hide', 'Ctrl + H / .'), row('Copy', 'Ctrl + Insert / XF86Copy')];
  assert.deepEqual(actions(find('ctrl shift x', rows, {})), ['Redo']);
  assert.deepEqual(actions(find('ctrl space k', rows, {})), ['Close tab']);
  assert.deepEqual(actions(find('alt 5', rows, {})), ['Go to tab']);
  assert.deepEqual(actions(find('ctrl .', rows, {})), ['Hide']);
});

test('a whole key name ranks above a word that only contains it', () => {
  const rows = [row('Workspace 1', 'SUPER + 1', { section: 'Workspaces' }), row('Close', 'SUPER + BACKSPACE', { section: 'Window' }),
    row('Menu', 'SUPER + SPACE', { section: 'System' })];
  assert.deepEqual(actions(find('space', rows, {})), ['Menu', 'Workspace 1', 'Close']);
  assert.deepEqual(actions(find('super space', rows, {})), ['Menu']);
});

test('ranking keeps a subgroup together', () => {
  const sections = find('move', desktopRows, {});
  const built = displaySections(buildSections(sections, { hideXf86Keys: true }));
  for (const section of built) {
    const headers = section.shortcuts.filter(shortcut => shortcut.subheader).map(shortcut => shortcut.title);
    assert.deepEqual(headers, [...new Set(headers)], section.title);
  }
});

test('a row found through one of its keys shows every chord', () => {
  const rows = [row('Copy', 'Ctrl + Shift + C / Ctrl + Insert')];
  assert.equal(find('insert', rows, {})[0].keyMatch, true);
  assert.equal(find('copy', rows, {})[0].keyMatch, false);
});

test('common key names find their keys', () => {
  const rows = [row('Terminal', 'SUPER + RETURN'), row('Next page', 'SUPER + Page_Down'), row('Scroll', 'Shift + Page Down')];
  assert.deepEqual(actions(find('enter', rows, {})), ['Terminal']);
  for (const query of ['pagedown', 'pgdn', 'page down', 'super pagedown'])
    assert.ok(actions(find(query, rows, {})).includes('Next page'), query);
});

test('a number matches whole words only', () => {
  const rows = [row('Switch to workspace 10', 'SUPER + 0'), row('Switch to workspace 1', 'SUPER + 1')];
  assert.deepEqual(actions(find('workspace 1', rows, {})), ['Switch to workspace 1']);
});

test('key ranges (1..9, 1–0, F1..F12) match individual keys in search', () => {
  const rows = [
    row('Move window to workspace 1..10', 'SUPER + ALT + 1–0'),
    row('Switch to tab 1 to 9', 'Alt + 1..9'),
    row('Function keys', 'Ctrl + F1..F12'),
  ];
  assert.deepEqual(actions(find('super alt 1', rows, {})), ['Move window to workspace 1..10']);
  assert.deepEqual(actions(find('super alt 0', rows, {})), ['Move window to workspace 1..10']);
  assert.deepEqual(actions(find('alt 5', rows, {})), [
    'Move window to workspace 1..10',
    'Switch to tab 1 to 9',
  ]);
  assert.deepEqual(actions(find('ctrl f3', rows, {})), ['Function keys']);
});
