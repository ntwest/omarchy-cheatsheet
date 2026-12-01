// Columns are as wide as their text. A section starts a new column. A column
// stops at the length limit, and the rest of that section continues in the
// next column to the right. Columns that do not fit the page width start the
// next page.

function entry(item) {
  return { header: item.header, subheader: item.subheader === true, subgroup: String(item.subgroup || ""),
    title: item.title, keys: item.keys, action: item.action };
}

function columnEntryLimit(pageHeight, rowHeight, rowSpacing) {
  var row = Math.max(1, Number(rowHeight) || 1);
  var gap = Math.max(0, Number(rowSpacing) || 0);
  var budget = pageHeight > 0 ? pageHeight : row;
  return Math.max(1, Math.floor((budget + gap) / (row + gap)));
}

function splitColumns(sections, maxEntries) {
  var limit = Math.max(1, maxEntries | 0);
  var columns = [];
  (sections || []).forEach(function(section, sectionIndex) {
    var shortcuts = section.shortcuts || [];
    if (shortcuts.length === 0)
      return;
    var index = 0;
    var opening = true;
    while (opening || index < shortcuts.length) {
      var entries = [];
      if (opening) {
        entries.push(entry({
          header: true, title: String(section.title || ""), keys: "", action: ""
        }));
        opening = false;
      }
      while (index < shortcuts.length && entries.length < limit) {
        entries.push(entry({
          header: false, subheader: shortcuts[index].subheader === true,
          subgroup: String(shortcuts[index].subgroup || ""),
          title: String(shortcuts[index].title || ""), keys: String(shortcuts[index].keys || ""),
          action: String(shortcuts[index].action || "")
        }));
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
