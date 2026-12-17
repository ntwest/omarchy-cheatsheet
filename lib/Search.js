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
// Other spellings people type for named keys, before compactKeys sees them.
var keyAliases = { pgdn: "pagedown", pgup: "pageup", del: "delete", ins: "insert", bksp: "backspace" };
// Key names compactKeys leaves as words.
var plainKeyNames = ["space", "home", "end", "print"];
var modifierGlyphs = "❖⌃⌥⇧";
var separators = /[\s/(),.:;&+·–—-]+/;

function queryWords(query) {
  var text = String(query || "").toLowerCase();
  var words = text.split(/[\s+]+/).filter(function(word) { return word !== ""; });
  // A lone plus means the plus key.
  return words.length === 0 && text.indexOf("+") >= 0 ? ["+"] : words;
}

function namesModifier(word) {
  return Object.prototype.hasOwnProperty.call(keyNames, word) && keyNames[word] !== "tab" && keyNames[word] !== "esc" ||
    word.length === 1 && modifierGlyphs.indexOf(word) >= 0;
}

function keyValue(word, compact) {
  var name = Object.prototype.hasOwnProperty.call(keyAliases, word) ? keyAliases[word] : word;
  if (Object.prototype.hasOwnProperty.call(keyNames, name))
    name = keyNames[name];
  return String(compact(name)).trim().toUpperCase();
}

// A word compactKeys turns into a glyph, or a plain key name such as space or F5.
function namesKey(word, compact) {
  var name = Object.prototype.hasOwnProperty.call(keyAliases, word) ? keyAliases[word] : word;
  return String(compact(name)).trim().toLowerCase() !== name || plainKeyNames.indexOf(name) >= 0 || /^f[0-9]{1,2}$/.test(name);
}

// Returns { word, key, value } for each query word. value is the compacted key.
function classify(words, compact) {
  var modifiers = words.some(namesModifier);
  return words.map(function(word) {
    var named = Object.prototype.hasOwnProperty.call(keyNames, word);
    var single = Array.from(word).length === 1;
    var alnum = /^[a-z0-9]$/.test(word);
    var key = named || single && (!alnum || modifiers || words.length === 1) ||
      modifiers && namesKey(word, compact);
    return { word: word, key: key, value: keyValue(word, compact) };
  });
}

// "Ctrl + Shift + Z / X" means Ctrl+Shift+X for the second choice: a bare
// key after " / " shares everything before the first chord's last key.
function alternatives(keys) {
  var list = String(keys || "").split(/\s+\/\s+/);
  var prefix = list[0].replace(/[^\s+]+\s*$/, "");
  return list.map(function(alternative, index) {
    var bare = alternative.trim();
    return index > 0 && prefix !== "" && (Array.from(bare).length === 1 || /^[0-9](?:[–-]|\.\.)[0-9]$/.test(bare))
      ? prefix + bare : alternative;
  });
}

// Chords as key-token sets, plus the lower-case names of non-modifier keys.
function keyIndex(keys, compact) {
  var chords = [];
  var names = [];
  alternatives(keys).forEach(function(alternative) {
    var tokens = {};
    String(compact(alternative)).split(/\s+/).forEach(function(token) {
      if (token === "" || token === "then")
        return;
      var chars = Array.from(token);
      while (chars.length > 1 && modifierGlyphs.indexOf(chars[0]) >= 0)
        tokens[chars.shift()] = true;
      var rest = chars.join("");
      tokens[rest.toUpperCase()] = true;
      var range = rest.match(/^([0-9])(?:[–-]|\.\.)([0-9])$/);
      var fRange = rest.match(/^F([0-9]+)(?:[–-]|\.\.)F([0-9]+)$/i);
      if (range) {
        var start = Number(range[1]);
        var end = Number(range[2]);
        if (start === 1 && end === 0) {
          for (var d = 1; d <= 9; d++)
            tokens[String(d)] = true;
          tokens["0"] = true;
        } else {
          for (var digit = start; digit <= end; digit++)
            tokens[String(digit)] = true;
        }
      } else if (fRange) {
        for (var fn = Number(fRange[1]); fn <= Number(fRange[2]); fn++)
          tokens["F" + fn] = true;
      } else if (chars.length > 1)
        names.push(rest.toLowerCase());
    });
    alternative.split(/[\s+]+/).forEach(function(token) {
      var name = token.toLowerCase();
      if (name.length > 1 && !Object.prototype.hasOwnProperty.call(keyNames, name) && name !== "then")
        names.push(name.replace(/_/g, ""));
    });
    chords.push(tokens);
  });
  return { chords: chords, names: names };
}

function splitWords(text) {
  return String(text || "").toLowerCase().split(separators).filter(function(word) { return word !== ""; });
}

// A number matches whole words only, so 1 does not find 10.
function startsWord(part, word) {
  return /^[0-9]+$/.test(word) ? part === word : part.indexOf(word) === 0;
}

function inside(text, word) {
  return word.length >= 3 && !/^[0-9]+$/.test(word) && text.indexOf(word) >= 0;
}

function wordMatch(word, text) {
  var lower = String(text || "").toLowerCase();
  return splitWords(lower).some(function(part) { return startsWord(part, word); }) || inside(lower, word);
}

// 0 means a key match, which never lowers rank; -1 means no match.
function textTier(word, row, index, extra, compact) {
  var label = String(row.label || row.action || "").toLowerCase();
  var action = String(row.action || "").toLowerCase();
  var value = keyValue(word, compact);
  if (index.names.some(function(name) { return name.indexOf(word) === 0; }) ||
      namesKey(word, compact) && index.chords.some(function(chord) { return chord[value] === true; }))
    return 0;
  var labelWords = splitWords(label);
  if (labelWords.length > 0 && startsWord(labelWords[0], word))
    return 1;
  if (labelWords.concat(splitWords(action)).some(function(part) { return startsWord(part, word); }))
    return 2;
  if (inside(label, word) || inside(action, word) || index.names.some(function(name) { return inside(name, word); }))
    return 3;
  if ([row.section, row.subgroup].concat(extra).some(function(text) { return wordMatch(word, text); }))
    return 4;
  return -1;
}

// Returns { tier, keyMatch } or null. keyMatch says a text word named a key.
function rowTier(row, parts, words, compact) {
  var index = keyIndex(row.keys, compact);
  var keyParts = parts.filter(function(part) { return part.key; });
  if (keyParts.length > 0 && !index.chords.some(function(chord) {
    return keyParts.every(function(part) { return chord[part.value] === true; });
  }))
    return null;
  var extra = wordsFor(row.appKey ? row.appKey + "|" + row.action : row.action, words);
  var weakest = 1;
  var keyMatch = false;
  for (var i = 0; i < parts.length; i++) {
    if (parts[i].key)
      continue;
    var tier = textTier(parts[i].word, row, index, extra, compact);
    if (tier < 0)
      return null;
    keyMatch = keyMatch || tier === 0;
    weakest = Math.max(weakest, tier);
  }
  return { tier: weakest, keyMatch: keyMatch };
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

function hasKeyWords(query, compact) {
  return classify(queryWords(query), compact || function(word) { return word; }).some(function(part) { return part.key; });
}

// rows: [{ tab, section, subgroup, label, action, keys, appKey, shortcut }]
// words: the search-words table. compact: ShortcutTransforms.compactKeys.
// Returns sections shaped like the sheet's own:
//   { tab, title, appKey, related, keyMatch, shortcuts }
// Sections are always ordered by tab order first, then by their best tier and
// sheet order within each tab, and the rows of one subgroup stay together.
// Tier 4 rows rank last in their section. A section whose rows are all tier 4
// is related and moves after the rest of its tab. keyMatch says some row was
// found through one of its keys, so the sheet should show every chord.
function search(query, rows, words, compact) {
  compact = compact || function(text) { return text; };
  var list = queryWords(query);
  if (list.length === 0)
    return [];
  var parts = classify(list, compact);
  var sections = [];
  var byKey = {};
  var tabOrder = {};
  var nextTab = 0;
  (rows || []).forEach(function(row, position) {
    var tab = String(row.tab || "");
    if (!Object.prototype.hasOwnProperty.call(tabOrder, tab))
      tabOrder[tab] = nextTab++;
    var result = rowTier(row, parts, words || {}, compact);
    if (!result)
      return;
    var key = tab + "\u0000" + String(row.section);
    if (!Object.prototype.hasOwnProperty.call(byKey, key)) {
      byKey[key] = { tab: tab, tabIndex: tabOrder[tab], title: String(row.section || ""), appKey: String(row.appKey || ""),
        hits: [], groups: {}, best: 4, position: position, keyMatch: false };
      sections.push(byKey[key]);
    }
    var section = byKey[key];
    var group = row.subgroup ? "sub:" + row.subgroup : "row:" + position;
    if (!Object.prototype.hasOwnProperty.call(section.groups, group))
      section.groups[group] = { tier: result.tier, position: position };
    section.groups[group].tier = Math.min(section.groups[group].tier, result.tier);
    section.best = Math.min(section.best, result.tier);
    section.keyMatch = section.keyMatch || result.keyMatch;
    section.hits.push({ tier: result.tier, position: position, group: group,
      shortcut: row.shortcut || { keys: row.keys, action: row.action } });
  });
  sections.sort(function(a, b) { return a.tabIndex - b.tabIndex || a.best - b.best || a.position - b.position; });
  return sections.map(function(section) {
    var hits = section.hits.slice().sort(function(a, b) {
      var first = section.groups[a.group];
      var second = section.groups[b.group];
      return first.tier - second.tier || first.position - second.position || a.tier - b.tier || a.position - b.position;
    });
    return { tab: section.tab, title: section.title, appKey: section.appKey, related: section.best === 4,
      keyMatch: section.keyMatch, shortcuts: hits.map(function(hit) { return hit.shortcut; }) };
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
