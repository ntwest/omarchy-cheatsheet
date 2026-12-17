// Columns are as wide as their text. A section starts a new column. A column
// stops at the length limit, and the rest of that section continues in the
// next column to the right. Columns that do not fit the page width start the
// next page.

function entry(item) {
  return { header: item.header, subheader: item.subheader === true, subgroup: String(item.subgroup || ""),
    title: item.title, keys: item.keys, action: item.action,
    manualUrl: String(item.manualUrl || ""), manualTopic: String(item.manualTopic || "") };
}

function columnEntryLimit(pageHeight, rowHeight, rowSpacing) {
  var row = Math.max(1, Number(rowHeight) || 1);
  var gap = Math.max(0, Number(rowSpacing) || 0);
  var budget = pageHeight > 0 ? pageHeight : row;
  return Math.max(1, Math.floor((budget + gap) / (row + gap)));
}

function entryHeight(item, metrics) {
  if (!metrics)
    return 1;
  var base = metrics.rowHeight;
  if (item.header)
    return base;
  if (item.subheader)
    return base + metrics.subgroupPadding;
  if (/\([^()]*\/[^()]*\)|\s+\/\s+|XF86|[\ue000-\uf8ff]|[\udb80-\udbbf][\udc00-\udfff]/i.test(String(item.keys || "")))
    return metrics.choiceRowHeight;
  return base;
}

function splitColumns(sections, maxEntries, options) {
  var limit = Math.max(1, maxEntries | 0);
  var opts = options && typeof options === "object" ? options : null;
  var metrics = opts && Number(opts.budget) > 0 ? {
    budget: Number(opts.budget),
    rowHeight: Math.max(1, Number(opts.rowHeight) || 1),
    choiceRowHeight: Math.max(1, Number(opts.choiceRowHeight) || Number(opts.rowHeight) || 1),
    rowSpacing: Math.max(0, Number(opts.rowSpacing) || 0),
    subgroupPadding: Math.max(0, Number(opts.subgroupPadding) || 0)
  } : null;
  var columns = [];
  (sections || []).forEach(function(section, sectionIndex) {
    var shortcuts = section.shortcuts || [];
    if (shortcuts.length === 0)
      return;
    var index = 0;
    var opening = true;
    while (opening || index < shortcuts.length) {
      var entries = [];
      var used = 0;
      if (opening) {
        var hdr = entry({
          header: true, title: String(section.title || ""), keys: "", action: "",
          manualUrl: String(section.manualUrl || ""), manualTopic: String(section.manualTopic || "")
        });
        entries.push(hdr);
        used = entryHeight(hdr, metrics);
        opening = false;
      }
      while (index < shortcuts.length) {
        var next = entry({
          header: false, subheader: shortcuts[index].subheader === true,
          subgroup: String(shortcuts[index].subgroup || ""),
          title: String(shortcuts[index].title || ""), keys: String(shortcuts[index].keys || ""),
          action: String(shortcuts[index].action || ""),
          manualUrl: String(shortcuts[index].manualUrl || ""),
          manualTopic: String(shortcuts[index].manualTopic || "")
        });
        // If a whole subgroup would fit in the next column, keep it together instead of splitting it.
        var subgroupCount = 1;
        var subgroupHeight = entryHeight(next, metrics);
        if (next.subheader && next.subgroup !== "") {
          for (var sg = index + 1; sg < shortcuts.length; sg++) {
            if (shortcuts[sg].subheader === true || String(shortcuts[sg].subgroup || "") !== next.subgroup)
              break;
            subgroupCount++;
            if (metrics)
              subgroupHeight += metrics.rowSpacing + entryHeight(shortcuts[sg], metrics);
          }
        }
        if (metrics) {
          var step = (entries.length > 0 ? metrics.rowSpacing : 0) + entryHeight(next, metrics);
          var lookahead = next.subheader && index + 1 < shortcuts.length
            ? metrics.rowSpacing + entryHeight(shortcuts[index + 1], metrics)
            : 0;
          var keepWholeSubgroup = next.subheader && entries.length > 0 &&
            subgroupHeight <= metrics.budget &&
            used + metrics.rowSpacing + subgroupHeight > metrics.budget;
          if (keepWholeSubgroup || (entries.length > 0 && used + step + lookahead > metrics.budget))
            break;
          used += step;
        } else {
          var keepWholeCount = next.subheader && entries.length > 0 &&
            subgroupCount <= limit && entries.length + subgroupCount > limit;
          if (keepWholeCount || entries.length >= limit)
            break;
        }
        entries.push(next);
        index++;
      }
      if (entries.length === 0)
        break;
      columns.push({ section: sectionIndex, entries: entries });
    }
  });
  return columns;
}

function packPages(widths, pageWidth, spacing, sections) {
  var gap = Math.max(0, Number(spacing) || 0);
  var limit = Math.max(1, Number(pageWidth) || 1);
  var pages = [];
  var page = [];
  var places = [];
  var frames = [];
  var at = 0;
  var clamped = (widths || []).map(function(width) {
    return Math.max(1, Math.min(limit, Number(width) || 1));
  });
  clamped.forEach(function(w, index) {
    var startsSection = !sections || index === 0 || sections[index] !== sections[index - 1];
    var needed = w;
    if (sections && startsSection) {
      for (var i = index + 1; i < clamped.length && sections[i] === sections[index]; i++)
        needed += gap + clamped[i];
      if (needed > limit)
        needed = w;
    }
    if (page.length > 0 && at + gap + needed > limit) {
      pages.push(page);
      page = [];
      at = 0;
    }
    var x = page.length === 0 ? 0 : at + gap;
    var place = { index: index, page: pages.length, x: x, width: w };
    page.push(place);
    places.push(place);
    at = x + w;
    if (page.length === 1 || startsSection) {
      frames.push({ page: place.page, x: x, width: w, first: index, last: index });
    } else {
      var frame = frames[frames.length - 1];
      frame.width = at - frame.x;
      frame.last = index;
    }
  });
  if (page.length)
    pages.push(page);
  return { pages: pages, places: places, frames: frames };
}

if (typeof module !== "undefined")
  module.exports = { columnEntryLimit, splitColumns, packPages };
