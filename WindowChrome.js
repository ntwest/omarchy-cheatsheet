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

if (typeof module !== "undefined")
  module.exports = { parseGaps, parseBorder };
