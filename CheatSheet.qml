import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import QtQuick
import qs.Commons
import qs.Ui
import "TabMemory.js" as TabMemory

// Shared renderer for the cheat sheet rail.
//
// The content engine is funcoder.app-shortcuts: `shortcuts.py current` works
// out what the focused window actually is (a web app by site, the program in
// the foreground of a terminal, or the window's own app), returns its stored
// shortcuts, and hands back the Hyprland bindings alongside. Nothing here
// duplicates that logic — this is a narrow-column view over the same helper.
//
// Both entry points mount this: SidePanelPage.qml embeds it in gshulga's side
// panel, Panel.qml gives it a right-docked layer surface of its own.
Item {
  id: root

  // Host-driven. The rail only polls while it is actually on screen.
  property bool active: false
  property bool horizontal: false
  property string dockEdge: ""
  // Tower display policy only. Laptop Fn/media keys need their own review.
  property bool hideXf86Keys: false
  signal dockRequested(string edge)

  readonly property string helper: {
    var home = String(Quickshell.env("HOME") || "");
    return home + "/.config/omarchy/plugins/funcoder.app-shortcuts/shortcuts.py";
  }

  property bool extraOptionsExpanded: false
  onExtraOptionsExpandedChanged: rebuild()

  property bool loading: false
  property bool refreshQueued: false
  property int contextGeneration: 0
  property int requestGeneration: 0
  property var requestWindow: null
  property string pendingCurrent: ""
  // One tab per app the focused window is showing, innermost first, then
  // Hyprland last: a terminal running herdr or tmux gives you the program in
  // the focused pane, the multiplexer, and Hyprland.
  property var layers: []
  property var hyprSections: []
  property var horizontalSections: []
  // Falls back to the first tab with something on it, so the rail is never a
  // blank column.
  property int tab: 0
  property var displayedWindow: null
  property string displayedPaneId: ""
  property int displayedGeneration: -1
  property string terminalWindowClass: ""

  property color foreground: Color.menu.text
  property color accent: Color.accent
  property string fontFamily: Style.font.menuFamily

  // The rail's own keys, read back out of the Hyprland bindings it just
  // fetched rather than hardcoded, so rebinding them in bindings.lua updates
  // the hint line instead of leaving it lying.
  property string toggleKeys: ""
  property string switchKeys: ""
  property string pageUpKeys: ""
  property string pageDownKeys: ""
  property string cycleEdgeKeys: ""
  property string extraOptionsKeys: ""

  function toggleExtraOptions() {
    root.extraOptionsExpanded = !root.extraOptionsExpanded;
  }

  // Each of these reads tab and layers directly rather than chaining off one
  // another: a binding whose dependency is another var property holding a JS
  // object does not reliably see it change, which left half of them stale and
  // the tab switch showing one list for every tab.
  function layerAt(index) {
    return index >= 0 && index < layers.length ? layers[index] : null;
  }

  readonly property bool showingApp: layerAt(tab) !== null
  readonly property var app: {
    var l = layerAt(tab);
    return l ? l.app : null;
  }
  readonly property string status: {
    var l = layerAt(tab);
    return l ? String(l.status || "") : "";
  }
  readonly property string errorText: {
    var l = layerAt(tab);
    return l ? String(l.error || "") : "";
  }
  readonly property string source: {
    var l = layerAt(tab);
    return l ? String(l.source || "") : "";
  }
  readonly property var appSections: {
    var l = layerAt(tab);
    return l && Array.isArray(l.sections) ? l.sections : [];
  }
  readonly property string appName: {
    var l = layerAt(tab);
    return l ? layerName(l) : "No window";
  }
  readonly property var tabs: {
    var names = [];
    for (var i = 0; i < layers.length; i++)
      names.push(layerName(layers[i]));
    names.push("Desktop");
    return names;
  }

  // Read tab through the same guard the others use. Indexing tabs directly
  // binds undefined for a frame whenever the chain gets shorter than the
  // current tab -- leaving a terminal running herdr drops three tabs to two
  // while tab is still 2 -- which QML reports as
  // "Unable to assign [undefined] to QString".
  readonly property string currentTabName: {
    var names = tabs;
    return tab >= 0 && tab < names.length ? String(names[tab] || "") : "";
  }

  // ---- state -----------------------------------------------------------------

  function parse(raw) {
    try {
      return JSON.parse(String(raw || "").trim() || "{}");
    } catch (e) {
      return {
        status: "failed",
        error: "Could not read helper output"
      };
    }
  }

  // Look a binding up by the description it carries in bindings.lua. Matching
  // on the description, not the key, is what makes the hints survive a rebind.
  function keysFor(label, fallback) {
    for (var i = 0; i < hyprSections.length; i++) {
      var list = hyprSections[i].shortcuts || [];
      for (var j = 0; j < list.length; j++) {
        if (String(list[j].action || "") === label)
          return String(list[j].keys || fallback);
      }
    }
    return fallback;
  }

  function refresh() {
    if (!active)
      return;
    // The helper can take a few seconds. Dropping a request that lands mid-call
    // leaves whatever was on screen before, which is how a reopen could show
    // stale content; queue it and run once the current call returns instead.
    if (currentProc.running || paneProc.running) {
      refreshQueued = true;
      return;
    }
    loading = true;
    requestWindow = ToplevelManager.activeToplevel;
    requestGeneration = contextGeneration;
    pendingCurrent = "";
    currentProc.command = [helper, "current"];
    currentProc.running = true;
  }

  function contextChanged() {
    contextGeneration++;
    if (active)
      focusDebounce.restart();
  }

  function requestIsCurrent() {
    return active && requestGeneration === contextGeneration &&
      requestWindow === ToplevelManager.activeToplevel;
  }

  function receiveCurrent(raw) {
    if (!requestIsCurrent()) {
      refreshQueued = active;
      return;
    }
    var data = parse(raw);
    var entries = Array.isArray(data.layers) && data.layers.length ? data.layers : [data];
    var hasHerdr = entries.some(function(entry) {
      return entry.app && entry.app.key === "tui:herdr";
    });
    if (hasHerdr) {
      pendingCurrent = raw;
      paneProc.running = true;
    } else {
      applyCurrent(raw, requestWindow, "");
    }
  }

  function receivePane(raw) {
    if (!requestIsCurrent()) {
      refreshQueued = active;
      return;
    }
    var result = parse(raw).result || {};
    var paneId = String((result.snapshot || {}).focused_pane_id || "");
    // An unavailable pane ID must not turn all herdr panes into one context.
    applyCurrent(pendingCurrent, paneId !== "" ? requestWindow : null, paneId);
  }

  function finishRefresh() {
    if (currentProc.running || paneProc.running)
      return;
    loading = false;
    if (refreshQueued) {
      refreshQueued = false;
      refresh();
    }
  }

  // Curated section order; keys and action text still come from live Hyprland.
  // Keep unmatched actions visible instead of guessing a binding or hiding it.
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

  function applyCurrent(raw, window, paneId) {
    var data = parse(raw);
    var previousKey = tabKeyAt(tab);
    var changedContext = displayedWindow !== window || displayedPaneId !== paneId;
    loading = false;
    terminalWindowClass = String((data.window || {}).class || "");
    hyprSections = groupDesktopBindings(Array.isArray(data.hyprland) ? data.hyprland : []);
    toggleKeys = keysFor("Cheat sheet", "SUPER SHIFT + K");
    switchKeys = keysFor("Cheat sheet: next tab", "SUPER SHIFT + BACKSLASH");
    pageUpKeys = keysFor("Cheat sheet: page up", "SUPER SHIFT + PAGE_UP");
    pageDownKeys = keysFor("Cheat sheet: page down", "SUPER SHIFT + PAGE_DOWN");
    cycleEdgeKeys = keysFor("Cheat sheet: cycle edge", "SUPER CTRL SHIFT + K");
    extraOptionsKeys = keysFor("Cheat sheet: extra options", "SUPER CTRL SHIFT + BACKSLASH");
    var next = [];
    if (Array.isArray(data.layers) && data.layers.length > 0) {
      for (var i = 0; i < data.layers.length; i++)
        next.push(toLayer(data.layers[i]));
    } else if (data.app) {
      // An older helper answers with one app and no layers.
      next.push(toLayer(data));
    }
    layers = next;
    // An app met for the first time is looked up in the background; poll until
    // the answer lands so the rail fills in without another keypress.
    if (pendingIndex() >= 0)
      pollTimer.start();
    else
      pollTimer.stop();

    TabMemory.prune(ToplevelManager.toplevels.values);
    displayedWindow = window;
    displayedPaneId = paneId;
    displayedGeneration = contextGeneration;
    var remembered = TabMemory.recall(window, paneId);
    tab = defaultTab();
    if (remembered === "desktop") {
      tab = layers.length;
    } else if (remembered !== "") {
      for (var j = 0; j < layers.length; j++) {
        if (tabKeyAt(j) === remembered) {
          tab = j;
          break;
        }
      }
    }

    if (changedContext || previousKey !== tabKeyAt(tab)) {
      list.contentY = 0;
      horizontalList.contentY = 0;
    }

    rebuild();
  }

  function layerName(entry) {
    var a = entry && entry.app;
    if (a && a.key === "app:foot" && terminalWindowClass === "herdr-foot")
      return "Foot-herdr";
    if (a && a.key === "app:kitty" && terminalWindowClass === "herdr-kitty")
      return "Kitty-herdr";
    return a ? String(a.name || a.key) : "No window";
  }

  function toLayer(data) {
    return {
      app: data.app || null,
      status: String(data.status || (data.error ? "failed" : "")),
      error: String(data.error || ""),
      source: String(data.source || ""),
      sections: Array.isArray(data.sections) ? data.sections : []
    };
  }

  function tabKeyAt(index) {
    if (index === layers.length)
      return "desktop";
    var layer = layerAt(index);
    return layer && layer.app ? String(layer.app.key || "") : "";
  }

  function pendingIndex() {
    for (var i = 0; i < layers.length; i++)
      if (layers[i].status === "pending" && layers[i].app)
        return i;
    return -1;
  }

  // An app with no stored shortcuts — or one still being looked up — would
  // leave an empty column, so fall through to the next tab that has something.
  function defaultTab() {
    for (var i = 0; i < layers.length; i++)
      if (layers[i].sections.length > 0 || layers[i].status === "pending")
        return i;
    return layers.length;
  }

  function setTab(index) {
    tab = (index + tabs.length) % tabs.length;
    if (displayedWindow === ToplevelManager.activeToplevel && displayedGeneration === contextGeneration)
      TabMemory.remember(displayedWindow, displayedPaneId, tabKeyAt(tab));
    list.contentY = 0;
    horizontalList.contentY = 0;
    rebuild();
  }

  // Driven from a Hyprland bind through the shell IPC. The rail never takes
  // keyboard focus, so a global bind is the only way it can hear a keypress.
  // The mouse wheel still works directly — the surface masks no pointer input.
  function switchTab() {
    setTab(tab + 1);
  }

  // Leave a little overlap between pages so a shortcut never falls in the seam.
  function pageBy(direction) {
    var view = horizontal ? horizontalList : list;
    var step = horizontal ? view.height : Math.max(Style.space(40), view.height * 0.9);
    var maxY = Math.max(0, view.contentHeight - view.height);
    view.contentY = Math.max(0, Math.min(maxY, view.contentY + direction * step));
  }

  function pageUp() {
    pageBy(-1);
  }
  function pageDown() {
    pageBy(1);
  }

  function relookup() {
    if (!showingApp || status === "pending")
      return;
    Quickshell.execDetached([helper, "lookup", String(app.key), "--force", "--background"]);
    var next = layers.slice();
    next[tab] = {
      app: app,
      status: "pending",
      error: "",
      source: source,
      sections: []
    };
    layers = next;
    rebuild();
    pollTimer.start();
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

  function compactShortcuts(shortcuts) {
    var rows = shortcuts.map(function (s) {
      return {
        keys: String(s.keys || ""),
        action: String(s.action || "")
      };
    });
    // Only pair known actions; arbitrary opposite words can change meaning.
    var pairs = [["Move cursor down", "Move cursor up", "Down / up"], ["Enter directory / open file", "Leave directory (go to parent)", "Enter dir or open file / parent"], ["Jump to top", "Jump to bottom", "Top / bottom"], ["Scroll down half page", "Scroll up half page", "Half page down / up"], ["Scroll down full page", "Scroll up full page", "Page down / up"], ["Back to previous directory", "Forward to next directory", "Previous / next directory"], ["Seek preview down", "Seek preview up", "Preview down / up"]];
    if (showingApp && app && app.key === "tui:yazi") {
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

  function visibleShortcuts(shortcuts) {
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

  // Prefer direct alternatives, but retain actions only reachable by prefix.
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

  function rebuild() {
    rowsModel.clear();
    var sections = showingApp ? appSections : hyprSections;
    var blocks = [];
    for (var i = 0; i < sections.length; i++) {
      var section = sections[i] || {};
      var shortcuts = Array.isArray(section.shortcuts) ? section.shortcuts : [];
      shortcuts = combineRelatedShortcuts(preferredShortcuts(compactShortcuts(visibleShortcuts(shortcuts)), extraOptionsExpanded), extraOptionsExpanded);
      if (shortcuts.length === 0)
        continue;
      blocks.push({ title: String(section.title || ""), shortcuts: shortcuts });
      rowsModel.append({
        header: true,
        title: String(section.title || ""),
        keys: "",
        action: ""
      });
      for (var j = 0; j < shortcuts.length; j++) {
        var s = shortcuts[j] || {};
        rowsModel.append({
          header: false,
          title: "",
          keys: String(s.keys || ""),
          action: String(s.action || "")
        });
      }
    }
    horizontalSections = blocks;
  }

  function statusText() {
    if (loading)
      return "Reading…";
    if (status === "pending")
      return "Looking up with Claude…";
    if (status === "failed")
      return errorText !== "" ? errorText : "Lookup failed";
    if (!showingApp)
      return hyprSections.length === 0 ? "No bindings found" : "Your desktop shortcuts";
    if (!app)
      return "Nothing focused";
    if (status === "missing")
      return "No shortcuts stored yet";
    var key = String(app.key || "");
    if (app.kind === "web")
      return "Web app · " + key.replace(/^web:/, "");
    if (app.kind === "tui")
      return "In terminal · " + key.replace(/^tui:/, "");
    return "Application";
  }

  Component.onCompleted: if (active)
    herdrEvents.connected = true

  onActiveChanged: {
    contextGeneration++;
    herdrEvents.connected = active;
    if (active) {
      refresh();
    } else {
      pollTimer.stop();
      refreshQueued = false;
    }
  }

  ListModel {
    id: rowsModel
  }

  Process {
    id: currentProc
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: root.receiveCurrent(text)
    }
    stderr: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var line = String(text).trim();
        if (line !== "")
          console.warn("ntw.cheatsheet: " + line);
      }
    }
    onExited: root.finishRefresh()
  }

  Process {
    id: paneProc
    // Snapshot reports the server's focus, independent of caller HERDR_* IDs.
    command: ["timeout", "2s", "herdr", "api", "snapshot"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: root.receivePane(text)
    }
    stderr: StdioCollector { }
    onExited: root.finishRefresh()
  }

  // Follow focus: the whole point of the rail is that it tracks whatever you
  // just switched to. Debounced so a burst of focus changes costs one call.
  Connections {
    target: ToplevelManager
    function onActiveToplevelChanged() {
      root.contextChanged();
    }
  }

  Timer {
    id: focusDebounce
    interval: 250
    onTriggered: root.refresh()
  }

  // herdr switches workspaces, tabs and panes inside one terminal window, so
  // focus never changes on Hyprland's side. Its socket API streams those
  // switches, plus a program starting or exiting in a pane; each one re-checks
  // through the same debounce as a focus change. Connected only while the
  // rail is on screen, and retried while herdr's server is not running.
  readonly property string herdrSocketPath: {
    var configured = String(Quickshell.env("HERDR_SOCKET_PATH") || "");
    if (configured !== "")
      return configured;
    return String(Quickshell.env("HOME") || "") + "/.config/herdr/herdr.sock";
  }

  Socket {
    id: herdrEvents
    path: root.herdrSocketPath
    parser: SplitParser {
      onRead: function (line) {
        var message = null;
        try {
          message = JSON.parse(line);
        } catch (e) {
          return;
        }
        if (message && message.error)
          console.warn("ntw.cheatsheet: herdr refused the event subscription: " + JSON.stringify(message.error));
        if (message && message.event && root.active) {
          if (/^(workspace|tab|pane)\.focused$/.test(String(message.event)))
            root.contextChanged();
          else
            focusDebounce.restart();
        }
      }
    }
    onConnectionStateChanged: {
      if (connected) {
        write(JSON.stringify({
          id: "ntw.cheatsheet",
          method: "events.subscribe",
          params: {
            subscriptions: [
              {
                type: "workspace.focused"
              },
              {
                type: "tab.focused"
              },
              {
                type: "pane.focused"
              },
              {
                type: "pane.agent_detected"
              },
              {
                type: "pane.exited"
              }
            ]
          }
        }) + "\n");
        flush();
      } else if (root.active) {
        herdrReconnect.start();
      }
    }
    onError: function (error) {
      if (root.active)
        herdrReconnect.start();
    }
  }

  Timer {
    id: herdrReconnect
    interval: 5000
    onTriggered: {
      if (!root.active || herdrEvents.connected)
        return;
      herdrEvents.connected = false;
      herdrEvents.connected = true;
    }
  }

  Timer {
    id: pollTimer
    interval: 2000
    repeat: true
    onTriggered: {
      if (!root.active) {
        stop();
        return;
      }
      root.refresh();
    }
  }

  Process {
    command: ["/usr/bin/cat", "/etc/hostname"]
    running: true
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        root.hideXf86Keys = String(text).trim() === "omarchy-main";
        root.rebuild();
      }
    }
  }

  // ---- view ------------------------------------------------------------------

  Column {
    anchors.fill: parent
    spacing: root.horizontal ? Style.space(2) : Style.spacing.sm

    // In top/bottom mode the title and tabs share one compact header row.
    Item {
      width: parent.width
      height: root.horizontal ? Math.max(headerTitle.height, tabStrip.height) : headerTitle.height + Style.spacing.sm + tabStrip.height
      Item {
        id: headerTitle
        width: root.horizontal ? Math.min(Style.space(220), parent.width * 0.25) : parent.width
        height: headerColumn.implicitHeight

        Column {
          id: headerColumn
          width: parent.width
          spacing: Style.space(2)

          Text {
            width: parent.width
            textFormat: Text.PlainText
            text: root.currentTabName
            color: root.foreground
            font.family: root.fontFamily
            font.pixelSize: Style.font.body
            font.bold: true
            elide: Text.ElideRight
          }

          Text {
            width: parent.width
            textFormat: Text.PlainText
            text: root.statusText()
            color: root.status === "failed" ? Color.urgent : root.foreground
            opacity: root.status === "failed" ? 0.9 : 0.55
            font.family: root.fontFamily
            font.pixelSize: Style.font.caption
            elide: Text.ElideRight
            wrapMode: Text.WordWrap
            maximumLineCount: 2
          }
        }

        MouseArea {
          anchors.fill: parent
          cursorShape: Qt.PointingHandCursor
          acceptedButtons: Qt.LeftButton | Qt.RightButton
          // Left cycles through the tabs, right forces a fresh lookup.
          onClicked: function (mouse) {
            if (mouse.button === Qt.RightButton)
              root.relookup();
            else
              root.setTab(root.tab + 1);
          }
        }
      }
      Row {
        id: tabStrip
        x: root.horizontal ? headerTitle.width + Style.space(12) : 0
        y: root.horizontal ? Math.max(0, (headerTitle.height - height) / 2) : headerTitle.height + Style.spacing.sm
        width: root.horizontal ? parent.width - x : parent.width
        spacing: Style.space(4)

        Repeater {
          model: root.tabs
          delegate: Rectangle {
            required property var modelData
            required property int index
            width: Math.min(root.horizontal ? Style.space(180) : tabStrip.width, (tabStrip.width - tabStrip.spacing * (root.tabs.length - 1)) / root.tabs.length)
            height: Math.max(Style.space(22), Style.font.caption + Style.space(10))
            radius: Style.cornerRadius > 0 ? height / 2 : 0
            color: root.tab === index ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.22) : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
            border.width: root.tab === index ? 1 : 0
            border.color: root.accent

            Text {
              anchors.centerIn: parent
              width: parent.width - Style.space(8)
              textFormat: Text.PlainText
              text: String(parent.modelData)
              color: root.foreground
              opacity: root.tab === parent.index ? 1.0 : 0.6
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              horizontalAlignment: Text.AlignHCenter
              elide: Text.ElideRight
            }

            MouseArea {
              anchors.fill: parent
              cursorShape: Qt.PointingHandCursor
              onClicked: root.setTab(parent.index)
            }
          }
        }
      }

    }

    Flow {
      visible: root.dockEdge !== ""
      width: parent.width
      height: visible ? implicitHeight : 0
      spacing: Style.space(8)
      Repeater {
        model: ["right", "top", "bottom"]
        delegate: Text {
          required property string modelData
          text: modelData
          color: root.dockEdge === modelData ? root.accent : root.foreground
          opacity: root.dockEdge === modelData ? 1 : 0.6
          font.family: root.fontFamily
          font.pixelSize: Style.font.caption
          MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: root.dockRequested(parent.modelData)
          }
        }
      }

      KeyCombo {
        text: root.compactKeys(root.cycleEdgeKeys)
        color: root.foreground
        opacity: 0.65
        fontFamily: Style.font.monoFamily || root.fontFamily
        fontSize: Style.font.caption
        symbolSize: Style.font.caption + Style.space(2)
        returnSize: Style.font.caption + Style.space(4)
      }
    }

    KeyLegend {
      width: parent.width
      color: root.foreground
      opacity: 0.7
      fontFamily: root.fontFamily
      fontSize: Style.font.caption
    }

    Item {
      width: parent.width
      height: Math.max(optionsLabel.implicitHeight, optionsKeys.implicitHeight)

      Text {
        id: optionsLabel
        width: Math.min(implicitWidth, Math.max(0, parent.width - optionsKeys.width - Style.space(6)))
        anchors.verticalCenter: parent.verticalCenter
        text: root.extraOptionsExpanded ? "Collapse options" : "Expand options"
        textFormat: Text.PlainText
        color: root.accent
        font.family: root.fontFamily
        font.pixelSize: Style.font.caption
        wrapMode: Text.WordWrap
      }

      KeyCombo {
        id: optionsKeys
        anchors.left: optionsLabel.right
        anchors.leftMargin: Style.space(6)
        anchors.verticalCenter: parent.verticalCenter
        text: root.compactKeys(root.extraOptionsKeys)
        color: root.accent
        fontFamily: Style.font.monoFamily || root.fontFamily
        fontSize: Style.font.caption
        symbolSize: Style.font.caption + Style.space(2)
        returnSize: Style.font.caption + Style.space(4)
      }

      MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onClicked: root.toggleExtraOptions()
      }
    }

    // The rail's own keys, spelled out under the tabs. Nothing else on screen
    // says how to switch, because the surface takes no keyboard focus. One
    // hint per line: the key names are long enough that a single centred line
    // wraps and strands the separator.
    Column {
      width: parent.width
      spacing: Style.space(1)
      visible: !root.horizontal
      height: visible ? implicitHeight : 0

      Repeater {
        model: [
          {
            keys: root.switchKeys,
            label: "switch"
          },
          {
            keys: root.pageDownKeys,
            label: "page down"
          },
          {
            keys: root.pageUpKeys,
            label: "page up"
          },
          {
            keys: root.toggleKeys,
            label: "close"
          }
        ]
        delegate: Item {
          required property var modelData
          width: root.width
          height: hintKeys.implicitHeight
          visible: String(modelData.keys) !== ""

          KeyCombo {
            id: hintKeys
            anchors.left: parent.left
            text: root.compactKeys(parent.modelData.keys)
            color: root.foreground
            opacity: 0.7
            fontFamily: Style.font.monoFamily || root.fontFamily
            fontSize: Style.font.caption
            symbolSize: Style.font.caption + Style.space(2)
            returnSize: Style.font.caption + Style.space(4)
          }

          Text {
            anchors.right: parent.right
            anchors.left: hintKeys.right
            anchors.leftMargin: Style.space(4)
            textFormat: Text.PlainText
            text: String(parent.modelData.label)
            color: root.foreground
            opacity: 0.35
            font.family: root.fontFamily
            font.pixelSize: Style.font.caption
            horizontalAlignment: Text.AlignRight
            elide: Text.ElideRight
          }
        }
      }
    }

    // Compact keys and actions share a row; both wrap in a narrow rail.
    Item {
      width: parent.width
      height: parent.height - y

      ListView {
        id: list
        visible: !root.horizontal
        width: parent.width
        height: parent.height
        clip: true
        spacing: Style.space(1)
        model: rowsModel
        boundsBehavior: Flickable.StopAtBounds

        delegate: Item {
          required property var model
          width: ListView.view ? ListView.view.width : 0
          height: model.header ? headerLabel.implicitHeight + Style.space(8) : rowColumn.implicitHeight + Style.space(3)

          Text {
            id: headerLabel
            visible: parent.model.header
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.bottomMargin: Style.space(2)
            textFormat: Text.PlainText
            text: String(parent.model.title).toUpperCase()
            color: root.accent
            font.family: root.fontFamily
            font.pixelSize: Style.font.caption
            font.bold: true
            elide: Text.ElideRight
          }

          Item {
            id: rowColumn
            visible: !parent.model.header
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            implicitHeight: Math.max(keyChip.height, actionLabel.implicitHeight + Style.space(2))

            Rectangle {
              id: keyChip
              width: Math.min(parent.width * 0.45, keysLabel.implicitWidth + Style.space(8))
              height: keysLabel.contentHeight + Style.space(4)
              radius: Math.round(Style.cornerRadius / 2)
              color: "transparent"
              border.width: 0
              border.color: "transparent"

              KeyCombo {
                id: keysLabel
                anchors.centerIn: parent
                width: parent.width - Style.space(8)
                text: root.compactKeys(rowColumn.parent.model.keys)
                color: root.foreground
                fontFamily: Style.font.monoFamily || root.fontFamily
                fontSize: Style.font.caption
                symbolSize: Style.font.caption + Style.space(2)
                returnSize: Style.font.caption + Style.space(4)
                returnOffset: Style.space(2)
              }
            }

            Text {
              id: actionLabel
              anchors.left: keyChip.right
              anchors.leftMargin: Style.space(5)
              anchors.right: parent.right
              anchors.top: parent.top
              anchors.topMargin: Style.space(2)
              textFormat: Text.PlainText
              text: String(rowColumn.parent.model.action)
              color: root.foreground
              opacity: 0.72
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              wrapMode: Text.WordWrap
            }
          }
        }

        // Empty state doubles as the pending state: a first-time app shows this
        // until the background lookup writes its file.
        Text {
          anchors.centerIn: parent
          width: parent.width - Style.space(12)
          visible: rowsModel.count === 0
          textFormat: Text.PlainText
          text: root.loading || root.status === "pending" ? "…" : (root.tab === 0 && !root.app ? "Focus a window" : "Nothing to show")
          color: root.foreground
          opacity: 0.45
          horizontalAlignment: Text.AlignHCenter
          wrapMode: Text.WordWrap
          font.family: root.fontFamily
          font.pixelSize: Style.font.caption
        }
      }

      Flickable {
        id: horizontalList
        visible: root.horizontal
        width: parent.width
        height: parent.height
        clip: true
        contentWidth: width
        contentHeight: sectionBlocks.implicitHeight
        flickableDirection: Flickable.VerticalFlick
        boundsBehavior: Flickable.StopAtBounds

        Flow {
          id: sectionBlocks
          width: horizontalList.width
          flow: Flow.LeftToRight
          spacing: 0

          Repeater {
            model: root.horizontalSections
            delegate: Item {
              id: sectionBlock
              required property var modelData
              width: Math.min(sectionBlocks.width, sectionColumn.childrenRect.width + Style.space(18))
              height: horizontalList.height

              Text {
                id: sectionHeading
                width: parent.width
                text: String(sectionBlock.modelData.title).toUpperCase()
                textFormat: Text.PlainText
                color: root.accent
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
                font.bold: true
                elide: Text.ElideRight
              }

              // Wrap complete section blocks across the panel. Their content
              // stays vertical, so paging and the wheel both move up/down.
              Flow {
                id: sectionColumn
                anchors.top: sectionHeading.bottom
                anchors.topMargin: Style.space(3)
                anchors.left: parent.left
                height: Math.max(1, sectionBlock.height - sectionHeading.height - Style.space(3))
                flow: Flow.TopToBottom
                spacing: Style.space(2)

                Repeater {
                  model: sectionBlock.modelData.shortcuts
                  delegate: Item {
                    id: shortcutRow
                    required property var modelData
                    width: Math.min(Style.space(280), horizontalList.width - Style.space(18))
                    height: Math.max(horizontalKeys.height, horizontalAction.implicitHeight)

                    Rectangle {
                      id: horizontalKeys
                      width: Math.min(parent.width * 0.45, horizontalKeyLabel.implicitWidth + Style.space(8))
                      height: horizontalKeyLabel.contentHeight + Style.space(2)
                      radius: Math.round(Style.cornerRadius / 2)
                      color: "transparent"
                      border.width: 0
                      border.color: "transparent"
                      KeyCombo {
                        id: horizontalKeyLabel
                        anchors.centerIn: parent
                        width: parent.width - Style.space(8)
                        text: root.compactKeys(shortcutRow.modelData.keys)
                        color: root.foreground
                        fontFamily: Style.font.monoFamily || root.fontFamily
                        fontSize: Style.font.caption
                        symbolSize: Style.font.caption + Style.space(2)
                        returnSize: Style.font.caption + Style.space(4)
                        returnOffset: Style.space(2)
                      }
                    }
                    Text {
                      id: horizontalAction
                      anchors.left: horizontalKeys.right
                      anchors.leftMargin: Style.space(5)
                      anchors.right: parent.right
                      text: String(shortcutRow.modelData.action)
                      textFormat: Text.PlainText
                      color: root.foreground
                      opacity: 0.72
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.caption
                      wrapMode: Text.WordWrap
                    }
                  }
                }
              }
            }
          }
        }
      }

      Text {
        anchors.centerIn: horizontalList
        width: parent.width - Style.space(12)
        visible: root.horizontal && root.horizontalSections.length === 0
        text: root.loading || root.status === "pending" ? "…" : (root.tab === 0 && !root.app ? "Focus a window" : "Nothing to show")
        textFormat: Text.PlainText
        color: root.foreground
        opacity: 0.45
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        font.family: root.fontFamily
        font.pixelSize: Style.font.caption
      }
    }
  }
}
