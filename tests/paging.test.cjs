const assert = require('node:assert/strict');
const test = require('node:test');
const { pagePosition } = require('../lib/ViewportPaging.js');

for (const originY of [0, 154.796875, -87.5]) {
  test(`rail paging respects a scroll origin of ${originY}`, () => {
    const view = { originY, contentY: originY, height: 100, contentHeight: 500 };
    assert.equal(pagePosition(view, -1, false, 40), originY);
    assert.equal(pagePosition(view, 1, false, 40), originY + 90);
    view.contentY = originY + 90;
    assert.equal(pagePosition(view, -1, false, 40), originY);
    view.contentY = originY + 390;
    assert.equal(pagePosition(view, 1, false, 40), originY + 400);
  });
  test(`horizontal paging and short content respect a scroll origin of ${originY}`, () => {
    const view = { originY, contentY: originY, height: 100, contentHeight: 500 };
    assert.equal(pagePosition(view, 1, true, 40), originY + 100);
    view.contentHeight = 20;
    assert.equal(pagePosition(view, 1, true, 40), originY);
  });
}

test('an inline rail header extends paging above the first shortcut', () => {
  const view = { originY: 20, contentY: -30, height: 100, contentHeight: 500 };
  assert.equal(pagePosition(view, -1, false, 40, -30), -30);
  assert.equal(pagePosition(view, 1, false, 40, -30), 60);
  view.contentY = 390;
  assert.equal(pagePosition(view, 1, false, 40, -30), 420);
});
