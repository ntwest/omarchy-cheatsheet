// Pure shortcut transformations, shared by QML and Node tests.
function groupDesktopBindings(sections) {
  var groups = [
    { title: "Windows: focus", match: /^(Focus on .*window|Reveal active window on top|(?:Previous|Next) window in current workspace)$/ },
    { title: "Window groups", match: /group/i },
    { title: "Desktop workspaces", match: /workspace/i },
    { title: "Window layout and size", match: /^(Swap window|Move window|Resize window|Expand window|Shrink window|Full screen|Full width|Tiled full screen|Close window|Close all windows|Toggle window|Pop window|Pseudo window|Save window width|Restore window width)/ },
    { title: "Apps and shortcut help", match: /^(Terminal|Browser|File manager|Herdr|Tmux|Keybindings|Cheat sheet|Omarchy menu|Apps menu|Editor|Obsidian|ChatGPT|Grok|Agent|Email|New email|Calendar|Signal|WhatsApp|Google|Music|YouTube|Docker|Passwords|Omawrite|X$|X Post)/ },
    { title: "Clipboard and capture", match: /copy|paste|cut|clipboard|screenshot|screenrecord|capture|color picker|OCR/i },
    { title: "Monitors and system", match: /monitor|display|brightness|audio|volume|mute|track|play|pause|media|keyboard|touchpad|power|lock|idle|battery|nightlight|zoom/i },
    { title: "Other desktop actions", match: /.*/ }
  ];
  for (var g = 0; g < groups.length; g++)
    groups[g].shortcuts = [];
  for (var i = 0; i < sections.length; i++) {
    var shortcuts = sections[i].shortcuts || [];
    for (var j = 0; j < shortcuts.length; j++) {
      var shortcut = shortcuts[j];
      for (var k = 0; k < groups.length; k++) {
        if (groups[k].match.test(String(shortcut.action || ""))) {
          groups[k].shortcuts.push(shortcut);
          break;
        }
      }
    }
  }
  return groups.filter(function(group) { return group.shortcuts.length > 0; });
}

function layerName(entry, terminalWindowClass) {
  var a = entry && entry.app;
  if (a && a.key === "app:foot" && terminalWindowClass === "herdr-foot")
    return "Foot-herdr";
  if (a && a.key === "app:kitty" && terminalWindowClass === "herdr-kitty")
    return "Kitty-herdr";
  return a ? String(a.name || a.key) : "No window";
}

function compactKeys(value) {
  return String(value || "")
    .replace(/\b(?:Ctrl|Control)\b/gi, "⌃")
    .replace(/\b(?:Alt|Mod1)\b/gi, "⌥")
    .replace(/\bShift\b/gi, "⇧")
    .replace(/\b(?:Super|Meta|Mod4)\b/gi, "❖")
    .replace(/\bInsert\b/gi, "Ins")
    .replace(/\bDelete\b/gi, "Del")
    .replace(/\b(?:Page[ _-]?Up|PgUp|Prior)\b/gi, "Pg↑")
    .replace(/\b(?:Page[ _-]?Down|PgDown|Next)\b/gi, "Pg↓")
    .replace(/\bComma\b/gi, ",")
    .replace(/\bPeriod\b/gi, ".")
    .replace(/\bBracketLeft\b/gi, "[")
    .replace(/\bBracketRight\b/gi, "]")
    .replace(/\bParenLeft\b/gi, "(")
    .replace(/\bParenRight\b/gi, ")")
    .replace(/\bBraceLeft\b/gi, "{")
    .replace(/\bBraceRight\b/gi, "}")
    .replace(/\bSemicolon\b/gi, ";")
    .replace(/\bColon\b/gi, ":")
    .replace(/\bBackslash\b/gi, "\\")
    .replace(/\bSlash\b/gi, "/")
    .replace(/\bMinus\b/gi, "-")
    .replace(/\bEqual\b/gi, "=")
    .replace(/\bPlus\b/gi, "+")
    .replace(/\bTab\b/gi, "⇥")
    .replace(/\b(?:Enter|Return)\b/gi, "⏎")
    .replace(/\bBackspace\b/gi, "⌫")
    .replace(/\b(?:Esc|Escape)\b/gi, "⎋")
    .replace(/\bLeft\b(?!\s*[⌃⌥⇧❖])/gi, "←")
    .replace(/\bRight\b(?!\s*[⌃⌥⇧❖])/gi, "→")
    .replace(/\bUp\b/gi, "↑")
    .replace(/\bDown\b/gi, "↓")
    .replace(/([⌃⌥⇧❖])\s*\+\s*/g, "$1")
    .replace(/([⌃⌥⇧❖])\s+(?=[⌃⌥⇧❖])/g, "$1")
    .replace(/([⌃⌥⇧❖])(?=\S)/g, "$1\u202f")
}

function compactShortcuts(shortcuts, appKey) {
  var rows = shortcuts.map(function (s) {
    return {
      keys: String(s.keys || ""),
      action: String(s.action || "")
    };
  });
  // Only pair known actions; arbitrary opposite words can change meaning.
  var pairs = [["Move cursor down", "Move cursor up", "Down / up"], ["Enter directory / open file", "Leave directory (go to parent)", "Enter dir or open file / parent"], ["Jump to top", "Jump to bottom", "Top / bottom"], ["Scroll down half page", "Scroll up half page", "Half page down / up"], ["Scroll down full page", "Scroll up full page", "Page down / up"], ["Back to previous directory", "Forward to next directory", "Previous / next directory"], ["Seek preview down", "Seek preview up", "Preview down / up"]];
  if (appKey === "tui:yazi") {
    for (var p = 0; p < pairs.length; p++) {
      var pair = pairs[p];
      var a = rows.findIndex(function (r) {
        return r.action === pair[0];
      });
      var b = rows.findIndex(function (r) {
        return r.action === pair[1];
      });
      if (a < 0 || b < 0)
        continue;
      var first = Math.min(a, b);
      var second = Math.max(a, b);
      rows[first] = {
        keys: rows[a].keys + " / " + rows[b].keys,
        action: pair[2]
      };
      rows.splice(second, 1);
    }
  }
  var grouped = [];
  for (var i = 0; i < rows.length; i++) {
    var row = rows[i];
    var same = grouped.findIndex(function (r) {
      return r.action === row.action && row.action !== "";
    });
    if (same >= 0)
      grouped[same].keys += " / " + row.keys;
    else
      grouped.push(row);
  }
  return grouped;
}

function visibleShortcuts(shortcuts, hideXf86Keys) {
  if (!hideXf86Keys)
    return shortcuts;
  var visible = [];
  for (var i = 0; i < shortcuts.length; i++) {
    var shortcut = shortcuts[i];
    var keys = String(shortcut.keys || "").split(/\s+\/\s+/).filter(function(alternative) {
      return !/\bXF86[A-Za-z0-9_]+\b/i.test(alternative);
    }).join(" / ");
    if (keys !== "")
      visible.push({ keys: keys, action: String(shortcut.action || "") });
  }
  return visible;
}

function preferredShortcuts(shortcuts, expanded) {
  if (expanded)
    return shortcuts;
  return shortcuts.map(function(shortcut) {
    var alternatives = String(shortcut.keys || "").split(/\s+\/\s+/);
    var direct = alternatives.filter(function(keys) {
      return !/\bthen\b|\bprefix\b/i.test(keys);
    });
    return {
      keys: (direct.length ? direct : alternatives).join(" / "),
      action: String(shortcut.action || "")
    };
  });
}

function combineRelatedShortcuts(shortcuts, expanded) {
  if (expanded)
    return shortcuts;
  var rows = shortcuts.map(function(row) {
    if (row.action.indexOf("Enter resize mode;") === 0 &&
        row.keys === "Ctrl + Space then Ctrl + Left / Ctrl + Space then Ctrl + Down / Ctrl + Space then Ctrl + Up / Ctrl + Space then Ctrl + Right")
      return { keys: "Ctrl + Space then Ctrl + Arrows", action: row.action };
    return row;
  });
  rows = rows.map(function(row) {
    var keys = row.keys.split(/\s+\/\s+/).map(function(alternative) {
      return alternative.replace(/^((?:(?:CTRL|ALT|SHIFT|SUPER|META) )+)[+] /i, function(_, mods) {
        return mods.trim().split(/\s+/).join(" + ") + " + ";
      });
    }).join(" / ");
    if (/\b1(?:\.\.|[–-])9\b/.test(keys))
      return { keys: keys.replace(/\b1(?:\.\.|[–-])9\b/g, "1–9"), action: row.action + " (1–9)" };
    return { keys: keys, action: row.action };
  });
  [["Switch to workspace ", 9], ["Move window to workspace ", 9], ["Move window silently to workspace ", 9], ["Switch to group window ", 5], ["Bar panel ", 9]].forEach(function(spec) {
    var action = spec[0];
    var count = spec[1];
    var indices = [];
    for (var n = 1; n <= count; n++)
      indices.push(rows.findIndex(function(row) { return row.action === action + n; }));
    if (indices.some(function(index) { return index < 0; }))
      return;
    var firstKeys = rows[indices[0]].keys;
    var prefix = firstKeys.slice(0, -1);
    if (!indices.every(function(index, i) { return rows[index].keys === prefix + (i + 1); }))
      return;
    var first = Math.min.apply(null, indices);
    rows[first] = { keys: prefix + "1–" + count, action: action + "1–" + count };
    indices.sort(function(a, b) { return b - a; }).forEach(function(index) {
      if (index !== first)
        rows.splice(index, 1);
    });
  });
  var groups = [
    [["Focus on left window", "Focus on below window", "Focus on above window", "Focus on right window"], "Focus window"],
    [["Swap window to the left", "Swap window down", "Swap window up", "Swap window to the right"], "Swap window"],
    [["Move window to group on left", "Move window to group on bottom", "Move window to group on top", "Move window to group on right"], "Move window into neighboring group"],
    [["Move workspace to left monitor", "Move workspace to down monitor", "Move workspace to up monitor", "Move workspace to right monitor"], "Move workspace to monitor"],
    [["Resize window left by 20 pixels", "Resize window down by 20 pixels", "Resize window up by 20 pixels", "Resize window right by 20 pixels"], "Resize window by 20 pixels"],
    [["Move grouped window focus left", "Move grouped window focus right"], "Previous / next window in group"],
    [["Move window earlier within group", "Move window later within group"], "Reorder window earlier / later"],
    [["Previous monitor", "Next monitor"], "Previous / next monitor"],
    [["Previous window in current workspace", "Next window in current workspace"], "Previous / next window in workspace"],
    [["Previous window in group", "Next window in group"], "Previous / next window in group"],
    [["Scroll active workspace backward", "Scroll active workspace forward"], "Scroll active workspace"],
    [["Expand window left", "Shrink window left"], "Expand / shrink window horizontally"],
    [["Expand window left a little", "Shrink window left a little"], "Expand / shrink window horizontally a little"],
    [["Expand window left a lot", "Shrink window left a lot"], "Expand / shrink window horizontally a lot"],
    [["Expand window down", "Shrink window up"], "Expand / shrink window vertically"],
    [["Expand window down a little", "Shrink window up a little"], "Expand / shrink window vertically a little"],
    [["Expand window down a lot", "Shrink window up a lot"], "Expand / shrink window vertically a lot"],
    [["Universal copy", "Universal cut", "Universal paste"], "Universal copy / cut / paste"],
    [["Monitor scaling down", "Monitor scaling up"], "Monitor scaling down / up"],
    [["Make webcam overlay smaller", "Make webcam overlay larger"], "Smaller / larger webcam overlay"],
    [["Zoom out", "Zoom in"], "Zoom out / in"],
    [["Save window width", "Restore window width"], "Save / restore window width"],
    [["Dismiss last notification", "Dismiss all notifications"], "Dismiss last / all notifications"],
    [["Increase reasoning effort", "Decrease reasoning effort"], "Increase / decrease reasoning effort"],
    [["Increase reasoning effort (alternate)", "Decrease reasoning effort (alternate)"], "Increase / decrease reasoning effort (alternate)"],
    [["Move to line start", "Move to line end"], "Line start / end"],
    [["Move one word left", "Move one word right"], "Previous / next word"],
    [["Delete to line start", "Delete to line end"], "Delete to line start / end"],
    [["Delete word backward", "Delete word forward"], "Delete word backward / forward"],
    [["Search prompt history (previous)", "Search prompt history (next)"], "Previous / next prompt history"],
    [["Move selection up", "Move selection down"], "Selection up / down"],
    [["Move selection up (alternate)", "Move selection down (alternate)"], "Selection up / down (alternate)"],
    [["Scroll down", "Scroll up"], "Scroll down / up"],
    [["Page down", "Page up"], "Page down / up"],
    [["Half page down", "Half page up"], "Half page down / up"],
    [["Previous tab", "Next tab"], "Previous / next tab"],
    [["Reorder tab earlier", "Reorder tab later"], "Reorder tab earlier / later"],
    [["New tab", "Rename tab", "Close tab"], "New / rename / close tab"],
    [["New workspace", "Rename workspace", "Close workspace"], "New / rename / close space"],
    [["Previous workspace", "Next workspace"], "Previous / next space"],
    [["Reorder space earlier", "Reorder space later"], "Reorder space earlier / later"],
    [["Previous agent", "Next agent"], "Previous / next agent"],
    [["Split right", "Split down"], "Split right / down"],
    [["Focus pane left", "Focus pane down", "Focus pane up", "Focus pane right"], "Focus pane"]
  ];
  for (var g = 0; g < groups.length; g++) {
    var actions = groups[g][0];
    var indices = actions.map(function(action) {
      return rows.findIndex(function(row) { return row.action === action; });
    });
    if (indices.some(function(index) { return index < 0; }))
      continue;
    var keys = [];
    indices.forEach(function(index) {
      keys = keys.concat(rows[index].keys.split(/\s+\/\s+/));
    });
    // Share only an identical modifier prefix. Every remaining key keeps its order.
    var prefix = keys[0].match(/^(?:(?:Ctrl|Control|Alt|Shift|Super|Meta) [+] )+/i);
    var common = prefix ? prefix[0] : "";
    while (common && !keys.every(function(key) { return key.indexOf(common) === 0; }))
      common = common.replace(/(?:Ctrl|Control|Alt|Shift|Super|Meta) [+] $/i, "");
    var choices = keys.map(function(key) { return key.slice(common.length); }).join(common ? "/" : " / ");
    if (common && /^left\/down\/up\/right$/i.test(choices))
      choices = "Arrows";
    var combined = common ? common + (choices === "Arrows" ? choices : "(" + choices + ")") : choices;
    var first = Math.min.apply(null, indices);
    rows[first] = { keys: combined, action: groups[g][1] };
    indices.sort(function(a, b) { return b - a; }).forEach(function(index) {
      if (index !== first)
        rows.splice(index, 1);
    });
  }
  return rows;
}

function buildSections(sections, options) {
  options = options || {};
  var blocks = [];
  for (var i = 0; i < sections.length; i++) {
    var section = sections[i] || {};
    var shortcuts = Array.isArray(section.shortcuts) ? section.shortcuts : [];
    shortcuts = visibleShortcuts(shortcuts, options.hideXf86Keys);
    shortcuts = compactShortcuts(shortcuts, options.appKey || "");
    shortcuts = preferredShortcuts(shortcuts, options.expanded);
    shortcuts = combineRelatedShortcuts(shortcuts, options.expanded);
    if (shortcuts.length > 0)
      blocks.push({ title: String(section.title || ""), shortcuts: shortcuts });
  }
  return blocks;
}

// The rail flattens the canonical sections only at its ListView boundary.
function flattenSections(sections) {
  var rows = [];
  sections.forEach(function(section) {
    rows.push({ header: true, title: section.title, keys: "", action: "" });
    section.shortcuts.forEach(function(shortcut) {
      rows.push({ header: false, title: "", keys: shortcut.keys, action: shortcut.action });
    });
  });
  return rows;
}

if (typeof module !== "undefined")
  module.exports = { groupDesktopBindings, layerName, compactKeys, compactShortcuts, visibleShortcuts, preferredShortcuts, combineRelatedShortcuts, buildSections, flattenSections };
