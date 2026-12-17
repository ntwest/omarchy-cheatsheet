const assert = require('node:assert/strict');
const test = require('node:test');
const { splitColumns } = require('../lib/ColumnPages.js');

test('count-limited columns move a whole subgroup to the next column', () => {
  const columns = splitColumns([{
    title: 'Window',
    shortcuts: [
      { action: 'Maximize' },
      { subheader: true, subgroup: 'Size', title: 'Size' },
      { subgroup: 'Size', action: 'Widen' },
      { subgroup: 'Size', action: 'Narrow' },
    ],
  }], 4);
  assert.deepEqual(columns.map(column => column.entries.map(row => row.title || row.action)), [
    ['Window', 'Maximize'],
    ['Size', 'Widen', 'Narrow'],
  ]);
});

test('an oversized subgroup starts with its first row when they fit together', () => {
  const columns = splitColumns([{
    title: 'Window',
    shortcuts: [
      { subheader: true, subgroup: 'Size', title: 'Size' },
      { subgroup: 'Size', action: 'Widen' },
      { subgroup: 'Size', action: 'Narrow' },
      { subgroup: 'Size', action: 'Reset' },
    ],
  }], 10, { budget: 25, rowHeight: 10, rowSpacing: 1, subgroupPadding: 2 });
  assert.deepEqual(columns.map(column => column.entries.map(row => row.title || row.action)), [
    ['Window'],
    ['Size', 'Widen'],
    ['Narrow', 'Reset'],
  ]);
});
