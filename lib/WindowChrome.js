// Hyprland window chrome for the cheat sheet card.
// general:gaps_out insets the card. general:border_size is the line around
// it, the same line other windows show and hide with the gaps toggle.

function parseJson(raw) {
  try {
    var json = JSON.parse(String(raw || ""));
    if (!json || typeof json !== "object")
      return null;
    return json;
  } catch (e) {
    return null;
  }
}

function parseGaps(raw) {
  var json = parseJson(raw);
  if (!json)
    return null;
  var parts = (String(json.css || "").match(/-?\d+(?:\.\d+)?/g) || []).map(Number);
  if (parts.length === 0 && isFinite(Number(json.int)))
    parts = [Number(json.int)];
  if (parts.length === 0)
    return null;
  var top = parts[0];
  var right = parts.length > 1 ? parts[1] : top;
  var bottom = parts.length > 2 ? parts[2] : top;
  var left = parts.length > 3 ? parts[3] : right;
  return { top: top, right: right, bottom: bottom, left: left };
}

function parseBorder(raw) {
  var json = parseJson(raw);
  if (!json || !isFinite(Number(json.int)) || Number(json.int) < 0)
    return null;
  return Math.round(Number(json.int));
}

function parsePayload(raw) {
  var json = parseJson(raw);
  return json && !Array.isArray(json) ? json : {};
}

function effectiveMaxExtent(screenExtent, minExtent, maxExtent, maxFraction, fallbackScreen) {
  var screen = isFinite(Number(screenExtent)) && Number(screenExtent) > 0 ? Number(screenExtent) : fallbackScreen;
  var minE = Math.max(1, Math.round(Number(minExtent) || 1));
  var maxE = Math.max(minE, Math.round(Number(maxExtent) || minE));
  var screenCap = Math.round(screen * maxFraction);
  return Math.max(minE, Math.min(maxE, screenCap));
}

function effectiveMaxWidth(screenWidth, minWidth, maxWidth) {
  return effectiveMaxExtent(screenWidth, Number(minWidth) || 210, Number(maxWidth) || 640, 0.45, 1920);
}

function effectiveMaxHeight(screenHeight, minHeight, maxHeight) {
  return effectiveMaxExtent(screenHeight, Number(minHeight) || 180, Number(maxHeight) || 640, 0.50, 1080);
}

function finiteNumber(value) {
  if (typeof value === "number")
    return isFinite(value) ? value : NaN;
  if (typeof value === "string" && value.trim() !== "") {
    var n = Number(value);
    return isFinite(n) ? n : NaN;
  }
  return NaN;
}

function resolveWidth(screenWidth, opts) {
  var o = opts && typeof opts === "object" ? opts : {};
  var rawScreen = finiteNumber(screenWidth);
  var screen = rawScreen > 0 ? rawScreen : 1920;
  var rawMin = finiteNumber(o.min);
  var minW = Math.max(1, Math.round(rawMin > 0 ? rawMin : 210));
  var hardMax = effectiveMaxWidth(screen, minW, finiteNumber(o.max));
  var overrideW = finiteNumber(o.override);
  if (overrideW > 0)
    return Math.round(Math.max(minW, Math.min(hardMax, overrideW)));
  var rawDefaultMin = finiteNumber(o.defaultMin);
  var autoMin = o.defaultMin !== undefined && rawDefaultMin > 0
    ? Math.max(minW, Math.min(hardMax, Math.round(rawDefaultMin)))
    : minW;
  var rawDefaultMax = finiteNumber(o.defaultMax);
  var autoMax = o.defaultMax !== undefined && rawDefaultMax > 0
    ? Math.max(autoMin, Math.min(hardMax, Math.round(rawDefaultMax)))
    : hardMax;
  var rawFraction = finiteNumber(o.fraction);
  var fraction = rawFraction > 0 ? rawFraction : 0.13;
  return Math.round(Math.max(autoMin, Math.min(autoMax, screen * fraction)));
}

function resolveHeight(screenHeight, opts) {
  var o = opts && typeof opts === "object" ? opts : {};
  var rawScreen = finiteNumber(screenHeight);
  var screen = rawScreen > 0 ? rawScreen : 1080;
  var rawMin = finiteNumber(o.min);
  var minH = Math.max(1, Math.round(rawMin > 0 ? rawMin : 180));
  var hardMax = effectiveMaxHeight(screen, minH, finiteNumber(o.max));
  var overrideH = finiteNumber(o.override);
  if (overrideH > 0)
    return Math.round(Math.max(minH, Math.min(hardMax, overrideH)));
  var rawDefaultMin = finiteNumber(o.defaultMin);
  var autoMin = o.defaultMin !== undefined && rawDefaultMin > 0
    ? Math.min(hardMax, Math.max(minH, Math.round(rawDefaultMin)))
    : minH;
  var rawFraction = finiteNumber(o.fraction);
  var fraction = rawFraction > 0 ? rawFraction : 0.25;
  return Math.round(Math.max(autoMin, Math.min(hardMax, screen * fraction)));
}

function stepWidth(currentWidth, delta, minWidth, maxWidth, screenWidth) {
  var minW = Math.max(1, Math.round(Number(minWidth) || 210));
  var hardMax = effectiveMaxWidth(screenWidth, minW, maxWidth);
  var base = isFinite(Number(currentWidth)) ? Number(currentWidth) : minW;
  var change = isFinite(Number(delta)) ? Number(delta) : 0;
  return Math.round(Math.max(minW, Math.min(hardMax, base + change)));
}

function stepHeight(currentHeight, delta, minHeight, maxHeight, screenHeight) {
  var minH = Math.max(1, Math.round(Number(minHeight) || 180));
  var hardMax = effectiveMaxHeight(screenHeight, minH, maxHeight);
  var base = isFinite(Number(currentHeight)) ? Number(currentHeight) : minH;
  var change = isFinite(Number(delta)) ? Number(delta) : 0;
  return Math.round(Math.max(minH, Math.min(hardMax, base + change)));
}

function parseStep(payload, defaultStep) {
  var rawDefault = finiteNumber(defaultStep);
  var fallback = Math.max(1, Math.round(rawDefault > 0 ? rawDefault : 40));
  if (!payload || typeof payload !== "object")
    return fallback;
  var step = finiteNumber(payload.step);
  if (step > 0)
    return Math.round(step);
  return fallback;
}

function sanitizeEdgesByMonitor(raw) {
  var validEdges = ["right", "top", "left", "bottom"];
  var out = {};
  if (!raw || typeof raw !== "object" || Array.isArray(raw))
    return out;
  var keys = Object.keys(raw);
  for (var i = 0; i < keys.length; i++) {
    var name = String(keys[i] || "").trim();
    var edge = raw[keys[i]];
    if (name !== "" && typeof edge === "string" && validEdges.indexOf(edge) >= 0)
      out[name] = edge;
  }
  return out;
}

function edgeForMonitor(edgesByMonitor, monitorName, fallbackEdge) {
  var validEdges = ["right", "top", "left", "bottom"];
  var name = typeof monitorName === "string" ? monitorName.trim() : "";
  if (name !== "" && edgesByMonitor && typeof edgesByMonitor === "object") {
    var mapped = edgesByMonitor[name];
    if (typeof mapped === "string" && validEdges.indexOf(mapped) >= 0)
      return mapped;
  }
  return typeof fallbackEdge === "string" && validEdges.indexOf(fallbackEdge) >= 0
    ? fallbackEdge
    : "bottom";
}

function parsePrefs(raw) {
  var json = parsePayload(raw);
  var railWidth = finiteNumber(json.railWidth);
  var horizontalHeight = finiteNumber(json.horizontalHeight);
  var validEdges = ["right", "top", "left", "bottom"];
  var edge = typeof json.edge === "string" && validEdges.indexOf(json.edge) >= 0 ? json.edge : "";
  var monitor = typeof json.monitor === "string" ? json.monitor.trim() : "";
  var showOnAllMonitors = typeof json.showOnAllMonitors === "boolean" ? json.showOnAllMonitors : false;
  var followFocusedMonitor = !showOnAllMonitors && typeof json.followFocusedMonitor === "boolean"
    ? json.followFocusedMonitor
    : false;
  return {
    railWidth: railWidth > 0 ? Math.round(railWidth) : 0,
    horizontalHeight: horizontalHeight > 0 ? Math.round(horizontalHeight) : 0,
    keepSelectedTab: typeof json.keepSelectedTab === "boolean" ? json.keepSelectedTab : true,
    hideXf86Keys: typeof json.hideXf86Keys === "boolean" ? json.hideXf86Keys : false,
    transparent: typeof json.transparent === "boolean" ? json.transparent : false,
    keyHoverTooltips: typeof json.keyHoverTooltips === "boolean" ? json.keyHoverTooltips : false,
    edge: edge,
    monitor: monitor,
    followFocusedMonitor: followFocusedMonitor,
    showOnAllMonitors: showOnAllMonitors,
    edgesByMonitor: sanitizeEdgesByMonitor(json.edgesByMonitor)
  };
}

function positiveRoundedOrNull(value) {
  var n = Number(value);
  return isFinite(n) && n > 0 ? Math.round(n) : null;
}

function assignBooleanFields(payload, entries) {
  for (var i = 0; i < entries.length; i++) {
    if (typeof entries[i][1] === "boolean")
      payload[entries[i][0]] = entries[i][1];
  }
}

function serializePrefs(railWidth, horizontalHeight, keepSelectedTab, hideXf86Keys, transparent, edge, keyHoverTooltips, monitor, followFocusedMonitor, showOnAllMonitors, edgesByMonitor) {
  var payload = {
    railWidth: positiveRoundedOrNull(railWidth),
    horizontalHeight: positiveRoundedOrNull(horizontalHeight)
  };
  assignBooleanFields(payload, [
    ["keepSelectedTab", keepSelectedTab],
    ["hideXf86Keys", hideXf86Keys],
    ["transparent", transparent],
    ["keyHoverTooltips", keyHoverTooltips],
    ["followFocusedMonitor", followFocusedMonitor],
    ["showOnAllMonitors", showOnAllMonitors]
  ]);
  if (typeof edge === "string" && ["right", "top", "left", "bottom"].indexOf(edge) >= 0)
    payload.edge = edge;
  if (typeof monitor === "string" && monitor.trim() !== "")
    payload.monitor = monitor.trim();
  var cleanEdges = sanitizeEdgesByMonitor(edgesByMonitor);
  if (Object.keys(cleanEdges).length > 0)
    payload.edgesByMonitor = cleanEdges;
  return JSON.stringify(payload, null, 2) + "\n";
}

function nextScreenName(screenNames, currentName) {
  var list = Array.isArray(screenNames)
    ? screenNames.map(function (name) { return typeof name === "string" ? name.trim() : ""; }).filter(Boolean)
    : [];
  if (list.length === 0)
    return "";
  if (list.length === 1)
    return list[0];
  var current = typeof currentName === "string" ? currentName.trim() : "";
  var idx = list.indexOf(current);
  if (idx < 0)
    return list[0];
  return list[(idx + 1) % list.length];
}

function packTabRows(naturalWidths, count, maxWidth, spacing, maxCols) {
  var rows = [];
  for (var i = 0; i < count; i++) {
    var w = Math.min(maxWidth, Math.max(0, Math.ceil(Number(naturalWidths[i]) || 0)));
    var row = rows.length > 0 ? rows[rows.length - 1] : null;
    if (row && row.items.length < maxCols && row.sum + spacing + w <= maxWidth) {
      row.items.push({ index: i, width: w });
      row.sum += spacing + w;
    } else {
      rows.push({ items: [{ index: i, width: w }], sum: w });
    }
  }
  return rows;
}

function placeTabRow(current, rowIndex, maxWidth, spacing, expandToFit, placements) {
  var shouldExpand = expandToFit && current.items.length > 1 && maxWidth > current.sum;
  var extra = shouldExpand ? (maxWidth - current.sum) / current.items.length : 0;
  var x = 0;
  for (var c = 0; c < current.items.length; c++) {
    var item = current.items[c];
    var isLast = c === current.items.length - 1;
    var itemWidth = shouldExpand && isLast
      ? Math.max(0, maxWidth - x)
      : Math.floor(item.width + extra);
    placements[item.index] = { row: rowIndex, col: c, x: x, width: itemWidth };
    x += itemWidth + spacing;
  }
  if (current.items.length === 0)
    return 0;
  var last = placements[current.items[current.items.length - 1].index];
  return last.x + last.width;
}

function layoutAppTabs(naturalWidths, availableWidth, gap, maxPerRow, expandToFit) {
  var count = Array.isArray(naturalWidths) ? naturalWidths.length : 0;
  var maxCols = Math.max(1, Number(maxPerRow) || 3);
  var maxWidth = Math.max(0, Number(availableWidth) || 0);
  var spacing = Math.max(0, Number(gap) || 0);
  var rows = packTabRows(naturalWidths, count, maxWidth, spacing, maxCols);
  var placements = new Array(count);
  var firstRowRight = 0;
  for (var r = 0; r < rows.length; r++) {
    var rowRight = placeTabRow(rows[r], r, maxWidth, spacing, expandToFit, placements);
    if (r === 0)
      firstRowRight = rowRight;
  }
  return {
    rows: rows.length,
    firstRowRight: firstRowRight,
    placements: placements
  };
}

function normalizeTabBarConfig(opts, spacing, globalCount, maxWidth) {
  var o = opts && typeof opts === "object" ? opts : {};
  return {
    groupGap: Math.max(spacing, Number(o.groupGap) || spacing * 3),
    expandToFit: o.expandToFit === true,
    maxAppPerRow: Math.max(1, Number(o.maxAppPerRow) || 3),
    maxGlobalPerRow: Number(o.maxGlobalPerRow) > 0 ? Math.floor(Number(o.maxGlobalPerRow)) : globalCount,
    preferredGlobalWidth: Number(o.preferredGlobalWidth) > 0 ? Number(o.preferredGlobalWidth) : maxWidth
  };
}

function sumTabWidths(widths, spacing) {
  var total = widths.reduce(function (sum, w) { return sum + w; }, 0);
  return total + Math.max(0, widths.length - 1) * spacing;
}

function layoutSingleRowTabBar(appWidths, globalWidths, maxWidth, spacing, groupGap, singleTotal, expandToFit) {
  var appCount = appWidths.length;
  var globalCount = globalWidths.length;
  var totalCount = appCount + globalCount;
  var shouldExpand = expandToFit && totalCount > 1 && maxWidth > singleTotal;
  var extra = shouldExpand ? (maxWidth - singleTotal) / totalCount : 0;
  var placements = [];
  var x = 0;
  for (var i = 0; i < appCount; i++) {
    var appW = Math.floor(appWidths[i] + extra);
    placements.push({ row: 0, col: i, x: x, width: appW });
    x += appW + spacing;
  }
  var appEnd = placements[appCount - 1].x + placements[appCount - 1].width;
  var dividerX = Math.floor(appEnd + groupGap / 2);
  x = appEnd + groupGap;
  for (var j = 0; j < globalCount; j++) {
    var isLast = j === globalCount - 1;
    var globalW = shouldExpand && isLast
      ? Math.max(0, maxWidth - x)
      : Math.floor(globalWidths[j] + extra);
    placements.push({ row: 0, col: appCount + j, x: x, width: globalW });
    x += globalW + spacing;
  }
  var last = placements[placements.length - 1];
  return {
    singleRow: true,
    rows: 1,
    appRows: 1,
    globalPerRow: globalCount,
    firstRowRight: last.x + last.width,
    dividerX: dividerX,
    placements: placements
  };
}

function layoutStackedTabBar(appWidths, globalWidths, maxWidth, spacing, cfg) {
  var globalCount = globalWidths.length;
  var appLayout = layoutAppTabs(appWidths, maxWidth, spacing, cfg.maxAppPerRow, cfg.expandToFit);
  var globalNameWidth = globalWidths.reduce(function (widest, w) { return Math.max(widest, w); }, 0);
  var fitsOneRow = globalCount > 0 && cfg.maxGlobalPerRow >= globalCount &&
    (maxWidth - (globalCount - 1) * spacing) / globalCount >= globalNameWidth;
  var globalPerRow = fitsOneRow
    ? globalCount
    : Math.min(Math.min(2, cfg.maxGlobalPerRow), Math.max(1, globalCount));
  var maxGlobalSlot = cfg.expandToFit ? maxWidth : cfg.preferredGlobalWidth;
  var globalTabWidth = globalCount > 0
    ? Math.max(0, Math.min(maxGlobalSlot, (maxWidth - (globalPerRow - 1) * spacing) / globalPerRow))
    : 0;
  var stacked = appLayout.placements.slice();
  for (var k = 0; k < globalCount; k++) {
    var row = appLayout.rows + Math.floor(k / globalPerRow);
    var col = k % globalPerRow;
    stacked.push({
      row: row,
      col: col,
      x: col * (globalTabWidth + spacing),
      width: globalTabWidth
    });
  }
  var globalRows = globalCount > 0 ? Math.ceil(globalCount / globalPerRow) : 0;
  var firstRowGlobalCount = Math.min(globalPerRow, globalCount);
  var firstRowGlobalRight = firstRowGlobalCount > 0
    ? firstRowGlobalCount * globalTabWidth + (firstRowGlobalCount - 1) * spacing
    : 0;
  return {
    singleRow: false,
    rows: appLayout.rows + globalRows,
    appRows: appLayout.rows,
    globalPerRow: globalPerRow,
    firstRowRight: appLayout.rows > 0 ? appLayout.firstRowRight : firstRowGlobalRight,
    dividerX: -1,
    placements: stacked
  };
}

function layoutTabBar(appNaturalWidths, globalNaturalWidths, availableWidth, gap, opts) {
  var apps = Array.isArray(appNaturalWidths) ? appNaturalWidths : [];
  var globals = Array.isArray(globalNaturalWidths) ? globalNaturalWidths : [];
  var maxWidth = Math.max(0, Number(availableWidth) || 0);
  var spacing = Math.max(0, Number(gap) || 0);
  var cfg = normalizeTabBarConfig(opts, spacing, globals.length, maxWidth);
  var appWidths = apps.map(function (w) { return Math.max(0, Math.ceil(Number(w) || 0)); });
  var globalWidths = globals.map(function (w) { return Math.max(0, Math.ceil(Number(w) || 0)); });
  var singleTotal = sumTabWidths(appWidths, spacing) + cfg.groupGap + sumTabWidths(globalWidths, spacing);

  if (apps.length > 0 && globals.length > 0 && cfg.maxGlobalPerRow >= globals.length && singleTotal <= maxWidth)
    return layoutSingleRowTabBar(appWidths, globalWidths, maxWidth, spacing, cfg.groupGap, singleTotal, cfg.expandToFit);
  return layoutStackedTabBar(appWidths, globalWidths, maxWidth, spacing, cfg);
}

function flowLineCount(widths, maxWidth, spacing) {
  var lines = 1;
  var x = 0;
  for (var i = 0; i < widths.length; i++) {
    var w = Math.min(maxWidth, Math.max(0, Number(widths[i]) || 0));
    if (x > 0 && x + spacing + w > maxWidth) {
      lines++;
      x = w;
    } else {
      x = x > 0 ? x + spacing + w : w;
    }
  }
  return lines;
}

function balancedFlowWidth(widths, maxWidth, spacing) {
  var list = Array.isArray(widths) ? widths.filter(function(w) { return Number(w) > 0; }) : [];
  var limit = Math.max(0, Math.floor(Number(maxWidth) || 0));
  var gap = Math.max(0, Number(spacing) || 0);
  if (list.length === 0 || limit <= 0)
    return 0;
  var total = list.reduce(function(sum, w) { return sum + w; }, 0) + Math.max(0, list.length - 1) * gap;
  if (total <= limit)
    return Math.ceil(total);
  var targetLines = flowLineCount(list, limit, gap);
  var lo = Math.min(limit, Math.ceil(Math.max.apply(null, list)));
  var hi = limit;
  while (lo < hi) {
    var mid = Math.floor((lo + hi) / 2);
    if (flowLineCount(list, mid, gap) <= targetLines)
      hi = mid;
    else
      lo = mid + 1;
  }
  return hi;
}

if (typeof module !== "undefined")
  module.exports = {
    parseGaps,
    parseBorder,
    parsePayload,
    effectiveMaxWidth,
    effectiveMaxHeight,
    resolveWidth,
    resolveHeight,
    stepWidth,
    stepHeight,
    parseStep,
    parsePrefs,
    serializePrefs,
    sanitizeEdgesByMonitor,
    edgeForMonitor,
    nextScreenName,
    layoutAppTabs,
    layoutTabBar,
    balancedFlowWidth
  };
