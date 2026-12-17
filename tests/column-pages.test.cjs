const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const { groupDesktopBindings, buildSections } = require('../lib/ShortcutTransforms.js');
const { displaySections } = require('../lib/DisplayLabels.js');
const { columnEntryLimit, splitColumns, packPages } = require('../lib/ColumnPages.js');

const row = (action) => ({ keys: 'SUPER + K', action });
const names = (column) => column.entries.map(item => item.header ? item.title : item.action);

test('a column stops after the length limit', () => {
  assert.equal(columnEntryLimit(140, 18, 2), 7);
  assert.equal(columnEntryLimit(0, 18, 2), 1);
});

test('a section starts a new column and a long section continues to the right', () => {
  const columns = splitColumns([
    { title: 'A', shortcuts: [row('A1'), row('A2')] },
    { title: 'B', shortcuts: [row('B1'), row('B2'), row('B3'), row('B4')] }
  ], 3);
  assert.deepEqual(columns.map(names), [
    ['A', 'A1', 'A2'],
    ['B', 'B1', 'B2'],
    ['B3', 'B4']
  ]);
});

test('columns keep the width they need and the row wraps to the next page', () => {
  const packed = packPages([120, 80, 200], 250, 10);
  assert.deepEqual(packed.places.map(place => [place.page, place.x, place.width]), [
    [0, 0, 120],
    [0, 130, 80],
    [1, 0, 200]
  ]);
  assert.equal(packPages([400], 250, 10).places[0].width, 250);
});

test('continuation columns share one frame and move together when they fit a page', () => {
  const packed = packPages([110, 90, 90, 90], 240, 10, [0, 1, 1, 2]);
  assert.deepEqual(packed.frames, [
    { page: 0, x: 0, width: 110, first: 0, last: 0 },
    { page: 1, x: 0, width: 190, first: 1, last: 2 },
    { page: 2, x: 0, width: 90, first: 3, last: 3 }
  ]);
});

test('an oversized section has just one frame on each page it spans', () => {
  const packed = packPages([90, 90, 90], 240, 10, [0, 0, 0]);
  assert.deepEqual(packed.frames, [
    { page: 0, x: 0, width: 190, first: 0, last: 1 },
    { page: 1, x: 0, width: 90, first: 2, last: 2 }
  ]);
});

test('a length of one puts the heading in its own column', () => {
  const columns = splitColumns([
    { title: 'A', shortcuts: [row('A1')] },
    { title: 'B', shortcuts: [row('B1')] }
  ], 1);
  assert.deepEqual(names(columns[0]), ['A']);
  assert.deepEqual(names(columns[1]), ['A1']);
  assert.deepEqual(names(columns[2]), ['B']);
  assert.deepEqual(names(columns[3]), ['B1']);
});

test('empty input produces no columns', () => {
  assert.deepEqual(splitColumns([], 4), []);
  assert.deepEqual(splitColumns([{ title: 'A', shortcuts: [] }], 4), []);
});

test('window gaps stays in the Bar and look column', () => {
  const input = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'desktop-bindings.json'), 'utf8'));
  const sections = displaySections(buildSections(groupDesktopBindings(input), {
    hideXf86Keys: true
  }));
  const columns = splitColumns(sections, columnEntryLimit(1880, 18, 2));
  const barAndLook = columns.find(column => column.entries[0] && column.entries[0].title === 'Bar and look');
  assert.ok(barAndLook);
  assert.equal(barAndLook.entries.filter(item => item.header).length, 1);
  assert.ok(barAndLook.entries.some(item => item.action === 'Window gaps'));
});

test('height-aware splitColumns accounts for taller XF86/icon rows so they do not clip at the bottom', () => {
  const section = {
    title: 'System',
    shortcuts: [
      { keys: 'XF86AudioMute', action: 'Mute' },
      { keys: 'XF86AudioMicMute', action: 'Mute microphone' },
      { keys: 'XF86AudioPlay / XF86AudioPause', action: 'Play / pause' },
      { keys: 'XF86Eject', action: 'Eject media' },
    ],
  };
  // Budget fits header (20) + 2 icon rows (28 each) + gaps = 80, NOT 3 icon rows (110).
  const cols = splitColumns([section], 10, {
    budget: 90,
    rowHeight: 20,
    choiceRowHeight: 28,
    rowSpacing: 2,
    subgroupPadding: 10,
  });
  assert.equal(cols.length, 2);
  assert.equal(cols[0].entries.length, 3); // header + 2 icon rows
  assert.equal(cols[1].entries.length, 2); // remaining 2 icon rows
});

test('height-aware splitColumns wraps tall choice-box subgroups before they overflow and keeps subheaders with their first row', () => {
  const section = {
    title: 'Window size',
    shortcuts: [
      { keys: 'SUPER + RMB', action: 'Resize window' },
      { subheader: true, subgroup: 'Adjust Width', title: 'Adjust Width', keys: '', action: '' },
      { subgroup: 'Adjust Width', keys: 'SUPER + (-/=)', action: '± 100 px' },
      { subgroup: 'Adjust Width', keys: 'SUPER + ALT + (-/=)', action: '± 25 px' },
      { subheader: true, subgroup: 'Adjust Height', title: 'Adjust Height', keys: '', action: '' },
      { subgroup: 'Adjust Height', keys: 'SUPER + SHIFT + (-/=)', action: '± 100 px' },
      { subgroup: 'Adjust Height', keys: 'SUPER + CTRL + (-/=)', action: '± 25 px' },
    ],
  };
  // Plain entry count would allow 6 items, but choice-box rows + subgroup padding are taller,
  // so Adjust Height moves cleanly to column 2 with its first row instead of being cut off.
  const columns = splitColumns([section], 6, {
    budget: 145,
    rowHeight: 20,
    choiceRowHeight: 28,
    rowSpacing: 2,
    subgroupPadding: 10,
  });
  assert.equal(columns.length, 2);
  assert.equal(columns[1].entries[0].subheader, true);
  assert.equal(columns[1].entries[0].title, 'Adjust Height');
});

test('splitColumns moves a whole subgroup to the next column instead of splitting it when it fits', () => {
  const section = {
    title: 'Window',
    shortcuts: [
      { keys: 'SUPER + J', action: 'Split direction' },
      { keys: 'SUPER + T', action: 'Float / tile' },
      { subheader: true, subgroup: 'Move to Workspace', title: 'Move to Workspace', keys: '', action: '' },
      { subgroup: 'Move to Workspace', keys: 'SUPER + SHIFT + (1-9/0)', action: 'Follow: 1-9, 0 (10)' },
      { subgroup: 'Move to Workspace', keys: 'SUPER + ALT + SHIFT + (1-9/0)', action: 'Stay: 1-9, 0 (10)' },
    ],
  };
  // Column 1 fits header (20) + 2 rows (40) + subheader (30) + 1 choice row (28) = 126,
  // NOT the second choice row (156). Because the whole Move to Workspace subgroup (90)
  // fits in column 2 (budget 140), it moves over intact instead of splitting.
  const cols = splitColumns([section], 10, {
    budget: 140,
    rowHeight: 20,
    choiceRowHeight: 28,
    rowSpacing: 2,
    subgroupPadding: 10,
  });
  assert.equal(cols.length, 2);
  assert.deepEqual(cols[0].entries.map(e => e.header ? e.title : e.action), ['Window', 'Split direction', 'Float / tile']);
  assert.equal(cols[1].entries.length, 3);
  assert.equal(cols[1].entries[0].title, 'Move to Workspace');
  assert.equal(cols[1].entries[1].action, 'Follow: 1-9, 0 (10)');
  assert.equal(cols[1].entries[2].action, 'Stay: 1-9, 0 (10)');
});
