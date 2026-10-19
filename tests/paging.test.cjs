const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const qml = fs.readFileSync(path.join(__dirname, '..', 'CheatSheet.qml'), 'utf8');
const definition = qml.match(/  function pageBy\(direction\) \{[\s\S]*?\n  \}/);
assert.ok(definition);
const makePager = new Function('horizontal', 'list', 'horizontalList', 'Style',
  `${definition[0]}; return pageBy;`);
const viewport = () => ({ height: 100, contentHeight: 500, contentY: 0, contentX: 17 });

test('bottom/top paging moves vertically and keeps horizontal position', () => {
  const side = viewport();
  const bottom = viewport();
  const page = makePager(true, side, bottom, { space: n => n });
  page(1);
  assert.equal(bottom.contentY, 90);
  assert.equal(bottom.contentX, 17);
  assert.equal(side.contentY, 0);
  page(-1);
  assert.equal(bottom.contentY, 0);
});

test('right rail still pages vertically and clamps at both ends', () => {
  const side = viewport();
  const bottom = viewport();
  const page = makePager(false, side, bottom, { space: n => n });
  page(-1);
  assert.equal(side.contentY, 0);
  side.contentY = 390;
  page(1);
  assert.equal(side.contentY, 400);
  assert.equal(bottom.contentY, 0);
});

test('content shorter than viewport stays at the top', () => {
  const bottom = { ...viewport(), contentHeight: 20 };
  makePager(true, viewport(), bottom, { space: n => n })(1);
  assert.equal(bottom.contentY, 0);
});
