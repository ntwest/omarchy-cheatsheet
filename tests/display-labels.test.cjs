const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const { groupDesktopBindings, buildSections } = require('../lib/ShortcutTransforms.js');
const { displayAction, displayTitle, displaySections } = require('../lib/DisplayLabels.js');

const input = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'desktop-bindings.json'), 'utf8'));

test('wordy desktop actions use a shorter label', () => {
  const expected = {
    'Toggle window gaps': 'Window gaps',
    'Toggle window transparency': 'Transparency',
    'Toggle single-window square aspect': 'Square one window',
    'Switch to workspace 1–9': 'Workspace 1–9',
    'Move window silently to workspace 1–9': 'Quiet move to 1–9',
    'Move window to workspace 10': 'Move to 10',
    'Switch to group window 1–5': 'Group 1–5',
    'Cheat sheet: page down': 'Sheet: page down',
    'Universal copy / cut / paste': 'Copy / cut / paste',
    'Dismiss last / all notifications': 'Dismiss notifications'
  };
  for (const [from, to] of Object.entries(expected)) {
    assert.equal(displayAction(from), to);
    assert.ok(to.length + 5 < from.length, from);
  }
});

test('short labels and unknown actions stay as written', () => {
  assert.equal(displayAction('Terminal'), 'Terminal');
  assert.equal(displayAction('Cheat sheet'), 'Cheat sheet');
  assert.equal(displayAction('A custom command'), 'A custom command');
  assert.equal(displayTitle('Section 3'), 'Section 3');
});

test('desktop sections draw the short titles and actions', () => {
  const shown = displaySections(buildSections(groupDesktopBindings(input), {
    hideXf86Keys: true
  }));
  assert.deepEqual(shown.map(section => section.title), [
    'Focus', 'Workspaces', 'Groups', 'Window', 'Window size', 'Window layout', 'Capture and tools', 'Apps',
    'Notifications', 'Bar and look', 'Monitors', 'System', 'Universal keys', 'Help'
  ]);
  const actions = shown.flatMap(section => section.shortcuts.map(row => row.action));
  assert.ok(actions.includes('Window gaps'));
  assert.equal(actions.includes('Toggle window gaps'), false);
  const rows = shown.flatMap(section => section.shortcuts);
  for (const row of rows)
    assert.ok(row.subheader === true ? row.title.length > 0 : row.action.length > 0);
});
