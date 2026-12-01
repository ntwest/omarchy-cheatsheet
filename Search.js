// Cheat sheet search. Pure functions shared by QML and Node tests.
//
// A query is split into words. Key words match keys only: modifier names,
// tab and esc, key glyphs, punctuation, and a single letter or digit when
// the query also names a modifier or is that one character. Every other word
// is a text word, matched against the label, the full action text, named keys,
// section and subgroup names, and the search-words table. A row matches when
// every word matches. Key matches never lower a row's rank; text words rank
// the row by its weakest word.

var keyNames = {
  ctrl: "ctrl", control: "ctrl", super: "super", win: "super", meta: "super", mod4: "super",
  alt: "alt", mod1: "alt", shift: "shift", tab: "tab", esc: "esc", escape: "esc"
};
var modifierGlyphs = "❖⌃⌥⇧";
var separators = /[\s/(),.:;&+·–—-]+/;

function queryWords(query) {
  return String(query || "").toLowerCase().split(/\s+/).filter(function(word) { return word !== ""; });
}

function namesModifier(word) {
  return Object.prototype.hasOwnProperty.call(keyNames, word) && keyNames[word] !== "tab" && keyNames[word] !== "esc" ||
    word.length === 1 && modifierGlyphs.indexOf(word) >= 0;
}

// Returns { key: bool, value: compacted key } for each query word.
function classify(words, compact) {
  var modifiers = words.some(namesModifier);
  return words.map(function(word) {
    var named = Object.prototype.hasOwnProperty.call(keyNames, word);
    var single = Array.from(word).length === 1;
    var alnum = /^[a-z0-9]$/.test(word);
    var key = named || single && (!alnum || modifiers || words.length === 1);
    var value = named ? compact(keyNames[word]) : compact(word);
    return { word: word, key: key, value: String(value).trim().toUpperCase() };
  });
}

// Chords as key-token sets, plus the lower-case names of non-modifier keys.
function keyIndex(keys, compact) {
  var chords = [];
  var names = [];
  String(keys || "").split(/\s+\/\s+/).forEach(function(alternative) {
    var tokens = {};
    String(compact(alternative)).split(/[\s+]+/).forEach(function(token) {
      if (token === "" || token === "then")
        return;
      var chars = Array.from(token);
      while (chars.length > 1 && modifierGlyphs.indexOf(chars[0]) >= 0)
        tokens[chars.shift()] = true;
      var rest = chars.join("");
      tokens[rest.toUpperCase()] = true;
      if (chars.length > 1)
        names.push(rest.toLowerCase());
    });
    alternative.split(/[\s+]+/).forEach(function(token) {
      var name = token.toLowerCase();
      if (name.length > 1 && !Object.prototype.hasOwnProperty.call(keyNames, name) && name !== "then")
        names.push(name);
    });
    chords.push(tokens);
  });
  return { chords: chords, names: names };
}

function splitWords(text) {
  return String(text || "").toLowerCase().split(separators).filter(function(word) { return word !== ""; });
}

function wordMatch(word, text) {
  var lower = String(text || "").toLowerCase();
  return splitWords(lower).some(function(part) { return part.indexOf(word) === 0; }) ||
    word.length >= 3 && lower.indexOf(word) >= 0;
}

// 0 means a key match, which never lowers rank; -1 means no match.
function textTier(word, row, index, extra) {
  var label = String(row.label || row.action || "").toLowerCase();
  var action = String(row.action || "").toLowerCase();
  if (index.names.some(function(name) { return name.indexOf(word) === 0 || word.length >= 3 && name.indexOf(word) >= 0; }))
    return 0;
  if (label.indexOf(word) === 0)
    return 1;
  if (splitWords(label).concat(splitWords(action)).some(function(part) { return part.indexOf(word) === 0; }))
    return 2;
  if (word.length >= 3 && (label.indexOf(word) >= 0 || action.indexOf(word) >= 0))
    return 3;
  if ([row.section, row.subgroup].concat(extra).some(function(text) { return wordMatch(word, text); }))
    return 4;
  return -1;
}

function rowTier(row, parts, words, compact) {
  var index = keyIndex(row.keys, compact);
  var keyParts = parts.filter(function(part) { return part.key; });
  if (keyParts.length > 0 && !index.chords.some(function(chord) {
    return keyParts.every(function(part) { return chord[part.value] === true; });
  }))
    return -1;
  var extra = wordsFor(row.appKey ? row.appKey + "|" + row.action : row.action, words);
  var weakest = 1;
  for (var i = 0; i < parts.length; i++) {
    if (parts[i].key)
      continue;
    var tier = textTier(parts[i].word, row, index, extra);
    if (tier < 0)
      return -1;
    weakest = Math.max(weakest, tier);
  }
  return weakest;
}

// An entry ending in * covers every action that starts with the rest.
function wordsFor(name, words) {
  if (Object.prototype.hasOwnProperty.call(words, name))
    return words[name];
  var out = [];
  Object.keys(words).forEach(function(key) {
    if (key.charAt(key.length - 1) === "*" && name.indexOf(key.slice(0, -1)) === 0)
      out = out.concat(words[key]);
  });
  return out;
}

// Local words, never shipped, add to the shipped table.
function mergeWords(base, local) {
  var out = {};
  [base, local].forEach(function(table) {
    Object.keys(table || {}).forEach(function(key) {
      if (Array.isArray(table[key]))
        out[key] = (out[key] || []).concat(table[key]);
    });
  });
  return out;
}

function hasKeyWords(query) {
  return classify(queryWords(query), function(word) { return word; }).some(function(part) { return part.key; });
}

// rows: [{ tab, section, subgroup, label, action, keys, appKey, shortcut }]
// words: the search-words table. compact: ShortcutTransforms.compactKeys.
// Returns sections shaped like the sheet's own: { tab, title, appKey, related, shortcuts }.
// Tier 4 rows rank last in their section. A section whose rows are all tier 4
// is related and moves after the rest, so a subgroup is never split.
function search(query, rows, words, compact) {
  compact = compact || function(text) { return text; };
  var list = queryWords(query);
  if (list.length === 0)
    return [];
  var parts = classify(list, compact);
  var sections = [];
  var byKey = {};
  (rows || []).forEach(function(row, position) {
    var tier = rowTier(row, parts, words || {}, compact);
    if (tier < 0)
      return;
    var hit = { tier: tier, position: position, shortcut: row.shortcut || { keys: row.keys, action: row.action } };
    var key = String(row.tab) + "\u0000" + String(row.section);
    if (!Object.prototype.hasOwnProperty.call(byKey, key)) {
      byKey[key] = { tab: String(row.tab || ""), title: String(row.section || ""), appKey: String(row.appKey || ""), hits: [] };
      sections.push(byKey[key]);
    }
    byKey[key].hits.push(hit);
  });
  // A section with no row better than tier 4 is only related to the query.
  var related = function(section) { return section.hits.every(function(hit) { return hit.tier === 4; }); };
  var ordered = sections.filter(function(section) { return !related(section); })
    .concat(sections.filter(related));
  return ordered.map(function(section) {
    var hits = section.hits.slice().sort(function(a, b) { return a.tier - b.tier || a.position - b.position; });
    return { tab: section.tab, title: section.title, appKey: section.appKey, related: related(section),
      shortcuts: hits.map(function(hit) { return hit.shortcut; }) };
  });
}

// Raw rows from sheet groups. label and subgroup map a full action text to
// its display label and subgroup ([name, label] or null).
function rows(groups, tab, appKey, label, subgroup) {
  var out = [];
  (groups || []).forEach(function(group) {
    (group.shortcuts || []).forEach(function(shortcut) {
      var action = String(shortcut.action || "");
      var sub = subgroup ? subgroup(action) : null;
      out.push({
        tab: String(group.tab || tab || ""), section: String(group.title || ""), subgroup: sub ? sub[0] : "",
        label: label ? label(action) : action, action: action, keys: String(shortcut.keys || ""),
        appKey: String(appKey || ""), shortcut: shortcut
      });
    });
  });
  return out;
}

if (typeof module !== "undefined")
  module.exports = { search, rows, hasKeyWords, mergeWords };
