function pagePosition(view, direction, horizontal, minimumStep) {
  var step = horizontal ? view.height : Math.max(minimumStep, view.height * 0.9);
  // ListView can shift its origin as it measures rows of different heights.
  var originY = Number(view.originY || 0);
  var maxY = originY + Math.max(0, view.contentHeight - view.height);
  return Math.max(originY, Math.min(maxY, view.contentY + direction * step));
}

if (typeof module !== "undefined")
  module.exports = { pagePosition };
