// Pure shortcut transformations, shared by QML and Node tests.
function groupDesktopBindings(sections) {
  // First match wins, so narrow groups come before broad ones. Desktop holds
  // workspaces (including scratchpad/Quake), notifications, and bar/dock/look;
  // Window holds focus, window controls, window groups, and window size; Apps
  // holds launchers, capture tools, dictation and universal keys; System holds
  // monitors, hardware, audio and power.
  var groups = [
    // The panel's own commands box lists these.
    { title: "Cheat sheet", skip: true, match: /^Cheat sheet\b/ },
    { title: "Windows: focus", tab: "Window", match: /^(Focus on .*window|Reveal active window on top|(?:Previous|Next) window in current workspace)$/,
      order: [
        /^Focus on (?:left|right|above|below) window$/,
        /^(?:Previous|Next) window in current workspace$/,
        /^Focus on (?:previous|next) window$/,
        /^Reveal active window on top$/
      ] },
    // Moving a window to a workspace is a window command.
    { title: "Desktop workspaces", match: /^(?:(?!Move window).*workspace|Toggle scratchpad|Toggle Quake console)/i,
      order: [
        /^Switch to workspace /,
        /^(?:Previous|Next) workspace$/,
        /^Former workspace$/,
        /^Scroll active workspace /,
        /^Toggle scratchpad$/,
        /^Toggle Quake console$/,
        /^(?:Cycle|Toggle) workspace layout$/,
        /^Cycle workspace layout back$/,
        /^Move workspace to .* monitor$/
      ] },
    // Controls for the focused window: its state, layout, and where it goes.
    { title: "Window controls", tab: "Window", match: /^(Close window$|Close all windows$|Full screen|Full width|Tiled full screen|Toggle window (?!gaps|grouping)|Toggle single-window|Pop window|Pseudo window|Minimize window|Toggle transparency|Swap window|Move window(?! to group\b| (?:earlier|later) within group\b))/,
      order: [
        /^Close window$/, /^Close all windows$/,
        /^Full screen$/, /^Full width$/, /^Tiled full screen$/,
        /^Toggle window floating/, /^Pop window/,
        /^Toggle window split$/, /^Swap window/, /^Move window$/,
        /^Pseudo window$/, /transparency/i, /^Toggle single-window/,
        /^Move window to .* monitor$/,
        /^Minimize window/, /^Move window to scratchpad$/, /^Move window to Quake console$/,
        /^Move window to workspace /, /^Move window silently to workspace /
      ] },
    { title: "Window size", tab: "Window", match: /^(Resize window|Expand window|Shrink window|Save window width|Restore window width)/,
      order: [/^Resize window$/, /^Resize window .* by 20 pixels$/,
        /^(?:Expand|Shrink) window (?:left|right)$/, /^(?:Expand|Shrink) window (?:left|right) a little$/, /^(?:Expand|Shrink) window (?:left|right) a lot$/,
        /^Save window width$/, /^Restore window width$/,
        /^(?:Expand|Shrink) window (?:up|down)$/, /^(?:Expand|Shrink) window (?:up|down) a little$/, /^(?:Expand|Shrink) window (?:up|down) a lot$/] },
    { title: "Window groups", tab: "Window", match: /group/i,
      order: [
        /^Toggle window grouping$/,
        /^Move active window out of group$/,
        /^(?:Previous|Next) window in group$/,
        /^Switch to group window /,
        /^Move grouped window focus /,
        /^Move window to group on /,
        /^Move window (?:earlier|later) within group$/
      ] },
    { title: "Shortcut help", tab: "Apps", match: /^(Keybindings|Tmux keybindings|Herdr keybindings)$/,
      order: [/^Keybindings$/, /^Tmux keybindings$/, /^Herdr keybindings$/] },
    { title: "Apps and shortcut help", tab: "Apps", match: /^(Apps$|Calculator$|Activity$|World clock$|Launch |Open app |Terminal|Browser|File manager|Herdr|Tmux|Omarchy menu|Apps menu|Editor|Obsidian|ChatGPT|Grok|Agent|Email|New email|Calendar|Signal|WhatsApp|Google|Music|YouTube|Docker|Passwords|Omawrite|X$|X Post)/,
      order: [
        /^Apps$/, /^Apps menu$/, /^Omarchy menu$/, /^(?:Launch |Open app )/,
        /^Terminal$/, /^Browser$/, /^Browser \(private\)$/, /^File manager$/, /^File manager \(cwd\)$/, /^Editor$/, /^Tmux$/, /^Herdr$/,
        /^Agents?$/, /^ChatGPT$/, /^Grok$/,
        /^Obsidian$/, /^Omawrite$/, /^Passwords$/, /^Calculator$/, /^Calendar$/, /^Activity$/, /^Docker$/, /^World clock$/,
        /^Email$/, /^New email$/, /^Signal$/, /^WhatsApp$/, /^Google Messages$/,
        /^Music$/, /^Music TUI$/, /^YouTube$/, /^Google Photos$/, /^Google Maps$/, /^Google\b/, /^X$/, /^X Post$/
      ] },
    { title: "Clipboard and capture", tab: "Apps", match: /clipboard|screenshot|screenrecord|capture|color picker|OCR|webcam overlay|Web App|^Transcode$|^Share$|^Emojis$/i,
      order: [
        /^Screenshot$/, /^Clipboard manager$/, /^Emojis$/, /^Color picker$/, /^Extract text \(OCR\)/,
        /^Screenrecording$/, /^Screenrecording with no audio$/, /^Capture menu$/,
        /^Make webcam overlay (?:smaller|larger)$/,
        /^Share$/, /^Transcode$/, /^Copy URL from Web App$/, /^Download Video from Web App$/
      ] },
    { title: "Keys sent to the app", tab: "Apps", match: /^(Universal (?:copy|cut|paste)|Select all$|Direct input for the terminal prefix|Compose key|Escape \(Caps Lock remap\)|Ctrl \(Caps Lock remap\)|Swap Caps Lock)/,
      order: [
        /^Universal (?:copy|cut|paste)$/, /^Select all$/,
        /^Compose key/, /^(?:Escape \(Caps Lock remap\)|Ctrl \(Caps Lock remap\)|Swap Caps Lock)/,
        /^Direct input for the terminal prefix$/
      ] },
    { title: "Dictation", tab: "Apps", match: /\bdictation\b/i,
      order: [/^Toggle dictation$/, /^(?:Start|Stop) dictation \(push-to-talk\)$/] },
    { title: "Notifications and reminders", match: /notification|^Dismiss$|reminder|^Show time$|^Toggle weather$/i,
      order: [
        /^Dismiss, invoke, or focus last notification$/,
        /^Dismiss (?:last notification|all notifications)$/,
        /^Invoke last notification$/,
        /^Control notifications with the keyboard$/,
        /^Open notification history$/,
        /^Toggle silencing notifications$/,
        /^Set reminder$/, /^Show reminders$/, /^Clear reminders$/,
        /^Show time$/, /^Toggle weather$/
      ] },
    { title: "Bar, menus and look", match: /^(Toggle top bar|Bar panel|Dock:|Toggle menu$|Theme menu|Background switcher|Toggle full screen desktop|Toggle window gaps)/,
      order: [
        /^Toggle top bar$/, /^Bar panel /, /^Dock:/, /^Toggle full screen desktop$/,
        /^Toggle menu$/, /^Theme menu$/, /^Background switcher$/, /^Toggle window gaps$/
      ] },
    { title: "Monitors and zoom", tab: "System", match: /^(?!Keyboard ).*(?:monitor|display|brightness|zoom|scaling)/i,
      order: [
        /^Brightness (?:down|up)$/, /^Brightness (?:down|up) precise$/, /^Brightness (?:minimum|maximum)$/,
        /^Display$/, /^(?:Previous|Next) monitor$/, /^Focus on (?:previous|next) monitor$/,
        /^Toggle laptop display$/, /^Toggle laptop display mirroring$/, /^Turn monitor back on$/,
        /^Zoom (?:out|in)$/, /^Zoom in \(JIS \+ key\)$/, /^Reset zoom$/,
        /^Monitor scaling (?:down|up)$/
      ] },
    { title: "Monitors and system", tab: "System", match: /bluetooth|hardware|network|wi-fi|system menu|input language|keyboard layout|webcam|audio|volume|mute|track|play|pause|media|keyboard|touchpad|power|lock|idle|battery|nightlight/i,
      order: [
        /^(?:Volume down|Volume up|Mute)$/, /^Volume (?:down|up) precise$/, /^Mute microphone$/, /^Audio$/, /^Switch audio output$/,
        /^(?:Play|Pause)$/, /^(?:Previous|Next) track$/, /^Switch media source$/, /^Eject media$/,
        /^Lock system$/, /^System menu$/, /^Power menu$/, /^Power$/, /^Toggle locking on idle$/, /^Show battery remaining$/,
        /^(?:Network|Wi-Fi)/i, /^Bluetooth$/, /^Hardware menu$/, /nightlight/i,
        /^Switch input language$/, /^Switch input language back$/, /keyboard layout/i,
        /^Keyboard brightness (?:down|up)$/, /^Keyboard backlight cycle$/,
        /^(?:Disable|Enable|Toggle) touchpad$/
      ] },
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
  groups.forEach(function(group) {
    if (!group.order)
      return;
    var rank = function(shortcut) {
      var action = String(shortcut.action || "");
      var at = group.order.findIndex(function(pattern) { return pattern.test(action); });
      return at < 0 ? group.order.length : at;
    };
    // Stable: rows with the same rank keep their source order.
    group.shortcuts = group.shortcuts.map(function(shortcut, index) { return { shortcut: shortcut, index: index }; })
      .sort(function(a, b) { return rank(a.shortcut) - rank(b.shortcut) || a.index - b.index; })
      .map(function(entry) { return entry.shortcut; });
  });
  var present = groups.filter(function(group) { return !group.skip && group.shortcuts.length > 0; });
  // On Apps, launchers come first and shortcut help last.
  var helpAt = present.findIndex(function(group) { return group.title === "Shortcut help"; });
  if (helpAt >= 0)
    present.push(present.splice(helpAt, 1)[0]);
  // On System, audio/media/power/hardware (System) comes before Monitors.
  var sysAt = present.findIndex(function(group) { return group.title === "Monitors and system"; });
  var monAt = present.findIndex(function(group) { return group.title === "Monitors and zoom"; });
  if (sysAt > monAt && monAt >= 0) {
    var sysGroup = present.splice(sysAt, 1)[0];
    present.splice(monAt, 0, sysGroup);
  }
  return present.map(function(group) {
    var section = { title: group.title, shortcuts: group.shortcuts };
    if (group.tab)
      section.tab = group.tab;
    return section;
  });
}

function layerName(entry, terminalWindowClass) {
  var a = entry && entry.app;
  if (a && a.key === "app:foot" && terminalWindowClass === "herdr-foot")
    return "Foot-herdr";
  if (a && a.key === "app:kitty" && terminalWindowClass === "herdr-kitty")
    return "Kitty-herdr";
  return a ? String(a.name || a.key) : "No window";
}

var xf86Icons = {
  xf86audioraisevolume: "\uf028",
  xf86audiolowervolume: "\uf027",
  xf86audiomute: "\ueee8",
  xf86audiomicmute: "\uf131",
  xf86audioplay: "\uf04b",
  xf86audiopause: "\uf04c",
  xf86audionext: "\uf051",
  xf86audioprev: "\uf048",
  xf86audiostop: "\uf04d",
  xf86eject: "\uf052",
  xf86monbrightnessup: "\uf185+",
  xf86monbrightnessdown: "\uf185-",
  xf86kbdbrightnessup: "\uf11c+",
  xf86kbdbrightnessdown: "\uf11c-",
  xf86kbdlightonoff: "\uf11c",
  xf86poweroff: "\uf011",
  xf86sleep: "\uf186",
  xf86screensaver: "\uf023",
  xf86calculator: "\uf1ec",
  xf86display: "\uf108",
  xf86touchpadtoggle: "\udb81\udff8",
  xf86touchpadon: "\udb81\udff8+",
  xf86touchpadoff: "\udb81\udff8-",
  xf86copy: "\uf0c5",
  xf86cut: "\uf0c4",
  xf86paste: "\uf0ea"
};

function compactKeys(value, layoutFamily) {
  var codeLabels = layoutFamily === "qwertz"
    ? { "34": "Ü", "35": "+", "60": ".", "61": "-" }
    : layoutFamily === "azerty"
      ? { "34": "^", "35": "$", "60": ":", "61": "!" }
      : { "34": "[", "35": "]", "60": ".", "61": "/" };
  var keys = String(value || "")
    .replace(/\bXF86([A-Za-z0-9_]+)\b/gi, function(match, rest) {
      var mapped = xf86Icons[match.toLowerCase()];
      return mapped !== undefined ? mapped : rest;
    })
    .replace(/\b(?:Alt|Mod1)\s*\+\s*Alt_([LR])\b/gi, function(_, side) { return side.toUpperCase() + "⌥"; })
    .replace(/\b(?:Ctrl|Control)\s*\+\s*(?:Ctrl|Control)_([LR])\b/gi, function(_, side) { return side.toUpperCase() + "⌃"; })
    .replace(/\bShift\s*\+\s*Shift_([LR])\b/gi, function(_, side) { return side.toUpperCase() + "⇧"; })
    .replace(/\b(?:Super|Meta|Mod4)\s*\+\s*(?:Super|Meta)_([LR])\b/gi, function(_, side) { return side.toUpperCase() + "❖"; })
    .replace(/\bAlt_([LR])\b/gi, function(_, side) { return side.toUpperCase() + "⌥"; })
    .replace(/\b(?:Ctrl|Control)_([LR])\b/gi, function(_, side) { return side.toUpperCase() + "⌃"; })
    .replace(/\bShift_([LR])\b/gi, function(_, side) { return side.toUpperCase() + "⇧"; })
    .replace(/\b(?:Super|Meta)_([LR])\b/gi, function(_, side) { return side.toUpperCase() + "❖"; })
    .replace(/\bISO_Level3_Shift\b/gi, "⇨")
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
    .replace(/\bLess\b/gi, "<")
    .replace(/\bGreater\b/gi, ">")
    .replace(/\bNumberSign\b/gi, "#")
    .replace(/\bApostrophe\b/gi, "'")
    .replace(/\bGrave\b/gi, "`")
    .replace(/\bAsciiTilde\b/gi, "~")
    .replace(/\bAsciiCircum\b/gi, "^")
    .replace(/\bBar\b/gi, "|")
    .replace(/\bUnderscore\b/gi, "_")
    .replace(/\bQuestion\b/gi, "?")
    .replace(/\bExclam\b/gi, "!")
    .replace(/\bKP_Add\b/gi, "Num+")
    .replace(/\bKP_Subtract\b/gi, "Num-")
    .replace(/\bKP_Enter\b/gi, "Num⏎")
    .replace(/\bcode:(34|35|60|61)\b/gi, function(_, code) {
      return codeLabels[code];
    })
    .replace(/\bTab\b/gi, "⇥")
    .replace(/\b(?:Enter|Return)\b/gi, "⏎")
    .replace(/\bBackspace\b/gi, "⌫")
    .replace(/\b(?:Esc|Escape)\b/gi, "⎋")
    .replace(/\bCaps_Lock\b/gi, "CapsLock")
    .replace(/\b(Left|Middle|Right)\s+Mouse\s+Button\b/gi, function(match) {
      return match[0].toUpperCase() + "MB";
    })
    .replace(/\bmouse_up\b/gi, "WheelUp")
    .replace(/\bmouse_down\b/gi, "WheelDown")
    .replace(/\bLeft\b(?!\s*[⌃⌥⇧❖])/gi, "←")
    .replace(/\bRight\b(?!\s*[⌃⌥⇧❖])/gi, "→")
    .replace(/\bUp\b/gi, "↑")
    .replace(/\bDown\b/gi, "↓")
    .replace(/([⌃⌥⇧❖⇨])\s*\+\s*/g, "$1")
    .replace(/([⌃⌥⇧❖⇨])\s+(?=[⌃⌥⇧❖⇨])/g, "$1");
  var modifierOrder = "❖⌃⌥⇧";
  return keys.split(/([ \t]+\/[ \t]+)/).map(function(alternative) {
    if (/\b(?:then|prefix)\b|,\s+\S/i.test(alternative))
      return alternative;
    // Sort a leading modifier run only when the chord has a key and no later modifiers.
    var chord = alternative.match(/^(\s*)([❖⌃⌥⇧]{2,})([^❖⌃⌥⇧]+)$/);
    if (!chord || !chord[3].trim())
      return alternative;
    var modifiers = chord[2].split("").sort(function(a, b) {
      return modifierOrder.indexOf(a) - modifierOrder.indexOf(b);
    }).join("");
    return chord[1] + modifiers + chord[3];
  }).join("")
    .replace(/([⌃⌥⇧❖⇨])(?=\S)/g, "$1\u202f")
}

// Rows that share an action become one row with alternative keys.
// Some sources write a two-step sequence as "Ctrl + X Ctrl + K". Mark the
// second step with "then" so it renders like other sequences. The first step
// must end in a single-character key, so "Shift + Page Up" stays one chord.
function markSequences(keys) {
  return keys.split(/\s+\/\s+/).map(function(alternative) {
    return alternative.replace(/^((?:(?:Ctrl|Control|Alt|Shift|Super|Meta) \+ )+[A-Za-z0-9]) (?![+]|then\b)(\S.*)$/i, "$1 then $2");
  }).join(" / ");
}

function compactShortcuts(shortcuts) {
  var grouped = [];
  for (var i = 0; i < shortcuts.length; i++) {
    var row = { keys: markSequences(String(shortcuts[i].keys || "")), action: String(shortcuts[i].action || "") };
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

// Only pair known actions; arbitrary opposite words can change meaning.
function pairAppActions(rows, appKey) {
  if (appKey !== "tui:yazi")
    return rows;
  rows = rows.slice();
  var pairs = [["Move cursor down", "Move cursor up", "Down / up"], ["Enter directory / open file", "Leave directory (go to parent)", "Enter dir or open file / parent"], ["Jump to top", "Jump to bottom", "Top / bottom"], ["Scroll down half page", "Scroll up half page", "Half page down / up"], ["Scroll down full page", "Scroll up full page", "Page down / up"], ["Back to previous directory", "Forward to next directory", "Previous / next directory"], ["Seek preview down", "Seek preview up", "Preview down / up"]];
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
  return rows;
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

// How general a chord is: lower is more general. Two-step chords, the
// mouse wheel and bare letter keys are usually extra ways in.
function chordRank(keys) {
  if (/\bthen\b|\bprefix\b/i.test(keys))
    return 3;
  if (/\bmouse(?:_up|_down|_left|_right|:\d+)\b|\bMouse\s+Button\b/i.test(keys))
    return 2;
  if (/^\s*[a-z]\s*$/i.test(keys))
    return 1;
  return 0;
}

// Four chords that differ only in the arrow key are one directional family.
function arrowFamily(alternatives) {
  var arrow = /\s*(?:Left|Right|Up|Down|[←→↑↓])\s*$/i;
  if (!alternatives.every(function(keys) { return arrow.test(keys); }))
    return false;
  var stem = alternatives[0].replace(arrow, "");
  return alternatives.every(function(keys) { return keys.replace(arrow, "") === stem; });
}

// Without allChords, an action with several chords keeps its most general one.
// An action named as a pair ("Previous / next") lists one key per action, so it keeps them all.
function preferredShortcuts(shortcuts, allChords) {
  if (allChords)
    return shortcuts;
  return shortcuts.map(function(shortcut) {
    var action = String(shortcut.action || "");
    var alternatives = String(shortcut.keys || "").split(/\s+\/\s+/);
    if (alternatives.length < 2 || arrowFamily(alternatives))
      return { keys: alternatives.join(" / "), action: action };
    if (/\s\/\s/.test(action)) {
      var direct = alternatives.filter(function(keys) { return chordRank(keys) < 3; });
      return { keys: (direct.length ? direct : alternatives).join(" / "), action: action };
    }
    var best = alternatives.reduce(function(chosen, keys) {
      return chordRank(keys) < chordRank(chosen) ? keys : chosen;
    });
    return { keys: best, action: action };
  });
}

var modifierRank = { super: 0, meta: 0, ctrl: 1, control: 1, alt: 2, shift: 3 };

// "Shift + Super + X" becomes "Super + Shift + X": modifiers always read ❖ ⌃ ⌥ ⇧.
// A two-step sequence keeps each step as written.
function canonicalModifiers(chord) {
  if (/\bthen\b|\bprefix\b/i.test(chord))
    return chord;
  var match = chord.match(/^((?:(?:Ctrl|Control|Alt|Shift|Super|Meta) \+ )+)(.*)$/i);
  if (!match)
    return chord;
  var mods = match[1].split(/\s*\+\s*/).filter(Boolean);
  mods.sort(function(a, b) { return modifierRank[a.toLowerCase()] - modifierRank[b.toLowerCase()]; });
  return mods.join(" + ") + " + " + match[2];
}

// Opposite keys read in one direction: decrease, back or previous first.
var oppositeKeys = [["-", "="], ["[", "]"], [",", "."], ["<", ">"], ["←", "→"], ["↑", "↓"], ["Pg↑", "Pg↓"], ["Home", "End"]];

function bareKey(chord) {
  return compactKeys(chord).replace(/[\u202f\s]/g, "");
}

// True when a pair of choices lists the forward key first.
function oppositePairReversed(parts) {
  if (parts.length !== 2)
    return false;
  var a = bareKey(parts[0]);
  var b = bareKey(parts[1]);
  // Shift + Tab goes back. Shift on other keys can mean anything ("Dismiss all").
  if (/⇥$/.test(a) && b === "⇧" + a)
    return true;
  if (/⇥$/.test(b) && a === "⇧" + b)
    return false;
  var modsA = a.match(/^[❖⌃⌥⇧]*/)[0];
  var modsB = b.match(/^[❖⌃⌥⇧]*/)[0];
  if (modsA !== modsB)
    return false;
  var keyA = a.slice(modsA.length).toLowerCase();
  var keyB = b.slice(modsB.length).toLowerCase();
  return oppositeKeys.some(function(pair) {
    return pair[1].toLowerCase() === keyA && pair[0].toLowerCase() === keyB;
  });
}

// The words beside the slash swap with the keys: "Zoom out / in" becomes
// "Zoom in / out", and "Previous / next tab" becomes "Next / previous tab".
function swapLabelPair(label) {
  var match = label.match(/^(.*?)(\S+) \/ (\S+)(.*)$/);
  if (!match)
    return label;
  var before = match[2];
  var after = match[3];
  if (match[1] === "") {
    before = before.charAt(0).toLowerCase() + before.slice(1);
    after = after.charAt(0).toUpperCase() + after.slice(1);
  }
  return match[1] + after + " / " + before + match[4];
}

function normalizeArrowShorthand(keys) {
  return String(keys || "").split(/\s+\/\s+/).map(function(part) {
    var normalized = part
      .replace(/\b([0-9])(?:\.\.|-)([0-9])\b/g, "$1–$2")
      .replace(/\bF(\d+)(?:\.\.|-)F?(\d+)\b/gi, "F$1–F$2")
      .replace(/^(.+?)\s*\(\s*hold\s*\)$/i, "Hold $1")
      .replace(/^Hold\s*\+\s*/i, "Hold ");
    if (/^\s*(?:Arrow\s+keys?|Arrows?)\s*$/i.test(normalized))
      return "Left / Right / Up / Down";
    return normalized.replace(/\b(?:Arrow\s+keys?|Arrows?)\b/gi, "(Left/Right/Up/Down)");
  }).join(" / ");
}

function combineRelatedShortcuts(shortcuts, ungrouped, appKey) {
  if (ungrouped)
    return shortcuts;
  var rows = pairAppActions(shortcuts, appKey || "").map(function(row) {
    if (row.action.indexOf("Enter resize mode;") === 0 &&
        row.keys === "Ctrl + Space then Ctrl + Left / Ctrl + Space then Ctrl + Down / Ctrl + Space then Ctrl + Up / Ctrl + Space then Ctrl + Right")
      return { keys: "Ctrl + Space then Ctrl + (Left/Right/Up/Down)", action: row.action };
    return row;
  });
  rows = rows.map(function(row) {
    var keys = row.keys.split(/\s+\/\s+/).map(function(alternative) {
      return canonicalModifiers(alternative.replace(/^((?:(?:CTRL|ALT|SHIFT|SUPER|META) )+)[+] /i, function(_, mods) {
        return mods.trim().split(/\s+/).join(" + ") + " + ";
      }));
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
    // Key 0 goes to workspace 10. With the same modifiers it joins the range.
    var ten = count === 9 ? rows.findIndex(function(row) { return row.action === action + "10" && row.keys === prefix + "0"; }) : -1;
    if (ten >= 0)
      indices.push(ten);
    var first = Math.min.apply(null, indices);
    rows[first] = ten >= 0
      ? { keys: prefix + "(1–9/0)", action: action + "1–9, 0 (10)" }
      : { keys: prefix + "1–" + count, action: action + "1–" + count };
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
    [["Move window to left monitor", "Move window to down monitor", "Move window to up monitor", "Move window to right monitor"], "Move window to monitor"],
    [["Resize window left by 20 pixels", "Resize window down by 20 pixels", "Resize window up by 20 pixels", "Resize window right by 20 pixels"], "Resize window by 20 pixels"],
    [["Move grouped window focus left", "Move grouped window focus right"], "Focus grouped window left / right"],
    [["Move window earlier within group", "Move window later within group"], "Reorder window earlier / later"],
    [["Previous monitor", "Next monitor"], "Previous / next monitor"],
    [["Previous window in current workspace", "Next window in current workspace"], "Previous / next window in workspace"],
    [["Previous window in group", "Next window in group"], "Previous / next window in group"],
    [["Scroll active workspace backward", "Scroll active workspace forward"], "Scroll active workspace"],
    [["Cycle workspace layout", "Cycle workspace layout back"], "Cycle workspace layout / back"],
    [["Switch input language", "Switch input language back"], "Switch input language / back"],
    [["Toggle scratchpad", "Toggle Quake console"], "Toggle scratchpad / Quake console"],
    [["Minimize window to the dock", "Move window to scratchpad", "Move window to Quake console"], "Move window to dock / scratchpad / Quake"],
    [["Expand window left", "Shrink window left"], "Window width"],
    [["Expand window left a little", "Shrink window left a little"], "Window width a little"],
    [["Expand window left a lot", "Shrink window left a lot"], "Window width a lot"],
    [["Expand window down", "Shrink window up"], "Window height"],
    [["Expand window down a little", "Shrink window up a little"], "Window height a little"],
    [["Expand window down a lot", "Shrink window up a lot"], "Window height a lot"],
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
    [["Focus pane left", "Focus pane down", "Focus pane up", "Focus pane right"], "Focus pane"],
    [["Volume down", "Volume up", "Mute"], "Volume down / up / mute"],
    [["Volume down precise", "Volume up precise"], "Volume down / up precise"],
    [["Play", "Pause"], "Play / pause"],
    [["Previous track", "Next track"], "Previous / next track"],
    [["Brightness down", "Brightness up"], "Brightness down / up"],
    [["Brightness down precise", "Brightness up precise"], "Brightness down / up precise"],
    [["Brightness minimum", "Brightness maximum"], "Brightness min / max"],
    [["Keyboard brightness down", "Keyboard brightness up"], "Keyboard brightness down / up"],
    [["Disable touchpad", "Enable touchpad", "Toggle touchpad"], "Touchpad off / on / toggle"]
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
    var parts = keys.map(function(key) { return key.slice(common.length); });
    var label = groups[g][1];
    if (oppositePairReversed(parts)) {
      parts.reverse();
      label = swapLabelPair(label);
    }
    var choices = parts.join(common ? "/" : " / ");
    if (common && /^left\/down\/up\/right$/i.test(choices))
      choices = "Left/Right/Up/Down";
    // Scale down adds Alt and scale up does not. Joining them on one line
    // turns the slash key into the alternative mark.
    if (groups[g][1] === "Monitor scaling down / up") {
      var earlier = Math.min.apply(null, indices);
      var down = rows[indices[0]];
      var up = rows[indices[1]];
      indices.slice().sort(function(a, b) { return b - a; }).forEach(function(index) {
        rows.splice(index, 1);
      });
      rows.splice(earlier, 0, down, up);
      continue;
    }
    var combined = common ? common + "(" + choices + ")" : choices;
    var first = Math.min.apply(null, indices);
    rows[first] = { keys: combined, action: label };
    indices.sort(function(a, b) { return b - a; }).forEach(function(index) {
      if (index !== first)
        rows.splice(index, 1);
    });
  }
  // Collapse push-to-talk start/stop pairs on the same key into a single Hold chord.
  var pttStart = rows.findIndex(function(row) { return /^Start dictation \(push-to-talk\)$/i.test(row.action); });
  if (pttStart >= 0) {
    var pttStop = rows.findIndex(function(row) {
      return /^Stop dictation \(push-to-talk\)$/i.test(row.action) && row.keys === rows[pttStart].keys;
    });
    rows[pttStart] = {
      keys: /^Hold\s+/i.test(rows[pttStart].keys) ? rows[pttStart].keys : "Hold " + rows[pttStart].keys,
      action: "Dictation (push-to-talk)"
    };
    if (pttStop >= 0 && pttStop !== pttStart)
      rows.splice(pttStop, 1);
  }
  return rows;
}

function buildSections(sections, options) {
  options = options || {};
  var blocks = [];
  for (var i = 0; i < sections.length; i++) {
    var section = sections[i] || {};
    var shortcuts = Array.isArray(section.shortcuts) ? section.shortcuts : [];
    shortcuts = shortcuts.map(orderEquivalentKeys);
    shortcuts = visibleShortcuts(shortcuts, options.hideXf86Keys);
    shortcuts = compactShortcuts(shortcuts);
    shortcuts = preferredShortcuts(shortcuts, options.allChords === true);
    shortcuts = combineRelatedShortcuts(shortcuts, options.ungrouped === true, options.appKey || "");
    shortcuts = shortcuts.map(function(row) {
      var normalized = normalizeArrowShorthand(row.keys);
      return normalized === row.keys ? row : { keys: normalized, action: row.action };
    });
    if (shortcuts.length > 0)
      blocks.push({ title: String(section.title || ""), shortcuts: shortcuts });
  }
  return blocks;
}

function equivalentKeyRank(chord) {
  if (/\bXF86[A-Za-z0-9_]+\b/i.test(String(chord || "")))
    return 60;
  var key = compactKeys(chord).replace(/^[❖⌃⌥⇧\u202f]+/, "").trim().toUpperCase();
  var functionKey = key.match(/^F([1-9]|[12][0-9]|3[0-5])$/);
  if (functionKey)
    return Number(functionKey[1]);
  var special = ["⎋", "⇥", "⏎", "SPACE", "⌫", "INS", "DEL",
    "HOME", "END", "PG↑", "PG↓", "←", "→", "↑", "↓"];
  var position = special.indexOf(key);
  if (position >= 0)
    return position === 0 ? 0 : 40 + position;
  if (/^[!-~]$/.test(key))
    return (/^[0-9A-Z]$/.test(key) ? 200 : 70) + key.charCodeAt(0);
  position = ["LMB", "MMB", "RMB"].indexOf(key);
  return position >= 0 ? 197 + position : -1;
}

function orderEquivalentKeys(shortcut) {
  if (!shortcut || shortcut.equivalentKeys !== true)
    return shortcut;
  var alternatives = String(shortcut.keys || "").split(/\s+\/\s+/);
  if (alternatives.length < 3 || alternatives.some(function(key) { return equivalentKeyRank(key) < 0; }))
    return shortcut;
  var first = alternatives.shift();
  alternatives.sort(function(a, b) { return equivalentKeyRank(a) - equivalentKeyRank(b); });
  return Object.assign({}, shortcut, { keys: [first].concat(alternatives).join(" / ") });
}

// The rail flattens the canonical sections only at its ListView boundary.
function flattenSections(sections) {
  var rows = [];
  sections.forEach(function(section) {
    rows.push({
      header: true, title: section.title, keys: "", action: "",
      manualUrl: String(section.manualUrl || ""), manualTopic: String(section.manualTopic || "")
    });
    section.shortcuts.forEach(function(shortcut) {
      rows.push({ header: false, subheader: shortcut.subheader === true, subgroup: String(shortcut.subgroup || ""),
        title: String(shortcut.title || ""),
        keys: shortcut.keys, action: shortcut.action,
        manualUrl: String(shortcut.manualUrl || ""), manualTopic: String(shortcut.manualTopic || "") });
    });
  });
  return rows;
}

if (typeof module !== "undefined")
  module.exports = { groupDesktopBindings, layerName, compactKeys, canonicalModifiers, oppositePairReversed, compactShortcuts, markSequences, pairAppActions, visibleShortcuts, preferredShortcuts, combineRelatedShortcuts, buildSections, flattenSections };
