function pagePosition(view, direction, horizontal, minimumStep, startY) {
  var step = horizontal ? view.height : Math.max(minimumStep, view.height * 0.9);
  // ListView can shift its origin as it measures rows of different heights.
  var originY = Number(view.originY || 0);
  if (startY === undefined)
    startY = originY;
  var maxY = Math.max(startY, originY + view.contentHeight - view.height);
  return Math.max(startY, Math.min(maxY, view.contentY + direction * step));
}

if (typeof module !== "undefined")
  module.exports = { pagePosition };
