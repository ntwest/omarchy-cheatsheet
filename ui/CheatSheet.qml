import QtQuick
import QtQuick.Controls
import Quickshell
import Quickshell.Io
import qs.Commons as Commons
import "../lib/TabMemory.js" as TabMemory
import "../lib/ShortcutTransforms.js" as Shortcuts
import "../lib/HelperResponse.js" as Response
import "../lib/ViewportPaging.js" as Paging
import "../lib/ColumnPages.js" as Columns
import "../lib/DisplayLabels.js" as Labels
import "../lib/ManualLinks.js" as ManualLinks
import "../lib/Search.js" as Search
import "../lib/WindowChrome.js" as WindowChrome
import "../service" as Service

// Shared renderer for the cheat sheet rail.
//
// The content engine is the bundled `shortcuts.py`: `shortcuts.py current`
// works out what the focused window actually is (a web app by site, the
// program in the foreground of a terminal, or the window's own app), returns
// its stored shortcuts, and hands back the Hyprland bindings alongside.
// Nothing here duplicates that logic — this is a narrow-column view over the
// helper.
//
// Panel.qml mounts this on a docked layer surface of its own.
Item {
  id: root
  objectName: "cheatSheet"
  readonly property var shortcutService: Service.ShortcutService

  // Host-driven. The rail only polls while it is actually on screen.
  property bool active: false
  property bool sessionLocked: false
  property bool ownHeldKeys: true
  property bool hostControlsHighlight: false
  property var externalPressedKeys: null
  property string externalLayoutFamily: ""
  readonly property var effectivePressedKeys: root.ownHeldKeys ? heldKeys.keys : (root.externalPressedKeys || ({}))
  readonly property string effectiveLayoutFamily: root.ownHeldKeys ? heldKeys.layoutFamily : (root.externalLayoutFamily || "qwerty")
  property bool horizontal: false
  property string dockEdge: ""
  property bool cycleMonitorEnabled: true
  // Opt-in preference (default false) to hide XF86 media/hardware keys.
  property bool hideXf86Keys: shortcutService.hideXf86Keys
  onHideXf86KeysChanged: rebuild()

  // Compact by default: one chord per action, related actions on one row.
  property bool allChords: false
  onAllChordsChanged: rebuild()
  property bool ungroupedOptions: false
  onUngroupedOptionsChanged: rebuild()
  property bool highlightPressedKeys: false
  readonly property string cheatsheetManualUrl: "https://ntwest.github.io/omarchy-cheatsheet/"
  property bool helpVisible: false
  property bool keyReferenceVisible: true
  property bool pagingHintsVisible: true
  property bool keepSelectedTab: true
  property bool transparent: false
  property bool keyHoverTooltips: false
  property string pinnedTabKey: ""
  signal toggleKeepTabRequested()
  signal toggleTransparencyRequested()
  signal closeRequested()
  signal cycleEdgeRequested()
  signal cycleMonitorRequested()
  signal widenRequested()
  signal narrowRequested()
  signal resetSizeRequested()
  signal configureRequested()
  // Search replaces the current tab with matches from every tab. It is the
  // only time the panel takes the keyboard; Panel.qml binds focus to this.
  property bool searching: false
  property string searchQuery: ""
  property var shippedWords: ({})
  property var localWords: ({})
  readonly property var searchWords: Search.mergeWords(shippedWords, localWords)

  function parseWords(text) {
    try {
      var data = JSON.parse(text);
      return data && typeof data === "object" && !Array.isArray(data) ? data : ({});
    } catch (e) {
      return ({});
    }
  }

  function filePath(name) {
    return decodeURIComponent(String(Qt.resolvedUrl(name)).replace(/^file:\/\//, ""));
  }

  FileView {
    path: root.filePath("SearchWords.json")
    printErrors: false
    onLoaded: root.shippedWords = root.parseWords(text())
  }

  // Personal words, never shipped. Missing is normal.
  FileView {
    path: root.filePath("../SearchWords.local.json")
    printErrors: false
    onLoaded: root.localWords = root.parseWords(text())
    onLoadFailed: root.localWords = ({})
  }

  function openSearch() {
    if (searching)
      return;
    searching = true;
    searchField.forceActiveFocus();
  }

  function closeSearch() {
    if (!searching && searchQuery === "" && searchField.text === "")
      return;
    searching = false;
    searchField.text = "";
    searchQuery = "";
    rebuild();
    scrollToStart();
  }

  function toggleSearch() {
    if (searching)
      closeSearch();
    else
      openSearch();
  }

  // Keys typed into the search field that are not text.
  function searchKey(key) {
    if (key === Qt.Key_Escape) {
      closeSearch();
      return true;
    }
    if (key === Qt.Key_PageDown || key === Qt.Key_PageUp) {
      pageBy(key === Qt.Key_PageDown ? 1 : -1);
      return true;
    }
    if (key === Qt.Key_Down || key === Qt.Key_Up) {
      keepAtStart = false;
      var view = horizontal ? horizontalList : list;
      var step = Commons.Style.space(40) * (key === Qt.Key_Down ? 1 : -1);
      view.contentY = Math.max(view.originY, Math.min(view.contentY + step,
        view.originY + Math.max(0, view.contentHeight - view.height)));
      return true;
    }
    return false;
  }

  function searchRows() {
    var rows = [];
    for (var i = 0; i < layers.length; i++) {
      var layer = layers[i] || {};
      rows = rows.concat(Search.rows(layer.sections || [], tabs[i], layer.app ? String(layer.app.key || "") : "",
        Labels.displayAction, Labels.subgroupFor));
    }
    var globalByTab = {};
    for (var j = 0; j < hyprSections.length; j++) {
      var group = hyprSections[j];
      var name = String(group.tab || "Desktop");
      if (!globalByTab[name])
        globalByTab[name] = [];
      globalByTab[name].push(group);
    }
    for (var k = 0; k < globalTabs.length; k++) {
      var globalName = globalTabs[k];
      if (globalByTab[globalName])
        rows = rows.concat(Search.rows(globalByTab[globalName], globalName, "", Labels.displayAction, Labels.subgroupFor));
    }
    return rows;
  }

  function searchSections() {
    var out = [];
    var keyQuery = Search.hasKeyWords(searchQuery, Shortcuts.compactKeys);
    Search.search(searchQuery, searchRows(), searchWords, Shortcuts.compactKeys).forEach(function(found) {
      // A row found through one of its keys shows every chord, so the key is on screen.
      Labels.displaySections(Shortcuts.buildSections([found], {
        appKey: found.appKey,
        hideXf86Keys: hideXf86Keys,
        allChords: allChords || keyQuery || found.keyMatch,
        ungrouped: ungroupedOptions
      }), found.appKey === "" ? ManualLinks : null).forEach(function(section) {
        out.push({
          title: (found.related ? "Related: " : "") + found.tab + " › " + section.title,
          shortcuts: section.shortcuts,
          manualUrl: String(section.manualUrl || ""),
          manualTopic: String(section.manualTopic || "")
        });
      });
    });
    return out;
  }

  property string lastManualUrl: ""
  property double lastManualOpenMs: 0

  function webappPatternForUrl(url) {
    var stripped = String(url || "").replace(/^https?:\/\//i, "").split("#")[0].split("?")[0].replace(/\/+$/, "");
    var slash = stripped.indexOf("/");
    if (slash < 0)
      return stripped.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    var host = stripped.slice(0, slash).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    var pathPart = stripped.slice(slash + 1).replace(/\//g, "_").replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    return pathPart ? host + "__" + pathPart + "_?" : host;
  }

  function openManualUrl(url) {
    var target = Response.sanitizeDocsUrl(url);
    if (!target)
      return;
    var now = Date.now();
    if (target === lastManualUrl && now - lastManualOpenMs < 1500)
      return;
    var sameTarget = target === lastManualUrl;
    lastManualUrl = target;
    lastManualOpenMs = now;
    if (typeof Quickshell !== "undefined" && typeof Quickshell.execDetached === "function") {
      if (target.indexOf("https://omarchy.org/manual/") === 0) {
        if (sameTarget) {
          Quickshell.execDetached(["omarchy-launch-or-focus-webapp", "omarchy\\.org__manual", target]);
        } else {
          Quickshell.execDetached([
            "bash", "-c",
            "for a in $(hyprctl clients -j | jq -r '.[] | select(.class | test(\"omarchy\\\\.org__manual\"; \"i\")) | .address'); do hyprctl dispatch closewindow \"address:$a\" >/dev/null 2>&1; done; exec omarchy-launch-webapp \"$1\"",
            "_", target
          ]);
        }
      } else if (target.indexOf("&") >= 0) {
        Qt.openUrlExternally(target);
      } else {
        var pattern = webappPatternForUrl(target);
        Quickshell.execDetached(["omarchy-launch-or-focus-webapp", pattern, target]);
      }
    } else {
      Qt.openUrlExternally(target);
    }
  }

  HeldKeys {
    id: heldKeys
    listening: root.ownHeldKeys && root.active && root.highlightPressedKeys
    sessionLocked: root.sessionLocked
    altGrLayout: root.boundRightModifiers.altgr === true
  }

  signal toggleKeyHighlightsRequested()

  function toggleKeyHighlights() {
    if (hostControlsHighlight)
      toggleKeyHighlightsRequested();
    else
      highlightPressedKeys = !highlightPressedKeys;
  }

  function togglePagingHints() {
    pagingHintsVisible = !pagingHintsVisible;
  }

  function toggleHelp() {
    helpVisible = !helpVisible;
    if (helpVisible)
      scrollReset.restart();
  }

  function toggleKeyReference() {
    keyReferenceVisible = !keyReferenceVisible;
    if (keyReferenceVisible)
      scrollReset.restart();
  }

  // Apply the reset after the host and inline guide have updated their geometry.
  Timer {
    id: scrollReset
    interval: 0
    onTriggered: root.scrollToStart()
  }

  property bool keepAtStart: true
  // A Timer dies with the sheet; Qt.callLater could run after teardown.
  onRailStartYChanged: if (keepAtStart) alignTimer.restart()
  Timer {
    id: alignTimer
    interval: 0
    onTriggered: root.alignScrollStart()
  }

  function alignScrollStart() {
    if (keepAtStart)
      scrollToStart();
  }

  function scrollToStart() {
    keepAtStart = true;
    list.cancelFlick();
    horizontalList.cancelFlick();
    if (!horizontal) {
      list.forceLayout();
      list.positionViewAtBeginning();
      list.contentY = railStartY;
    } else {
      horizontalList.contentY = horizontalList.originY;
    }
  }

  readonly property bool loading: shortcutService.loading
  readonly property real railStartY: list.headerItem && list.headerItem.height > 0 ? list.headerItem.y : list.originY
  readonly property real scrollY: horizontal ? horizontalList.contentY - horizontalList.originY
    : list.contentY - railStartY
  // One tab per app the focused window is showing, innermost first, then
  // Hyprland last: a terminal running herdr or tmux gives you the program in
  // the focused pane, the multiplexer, and Hyprland.
  property var layers: []
  readonly property var globalTabs: ["Desktop", "Window", "Apps", "System"]
  property var hyprSections: []
  property var sections: []
  readonly property var rows: Shortcuts.flattenSections(sections)
  // Falls back to the first tab with something on it, so the rail is never a
  // blank column.
  property int tab: 0
  property var displayedWindow: null
  property string displayedPaneId: ""
  property int displayedGeneration: -1
  property string terminalWindowClass: ""
  property string refreshError: ""

  property color foreground: Commons.Color.menu.text
  property color accent: Commons.Color.accent
  property color partialPressedColor: root.foreground
  property color chordAccent: root.accent
  property string fontFamily: Commons.Style.font.menuFamily

  // The rail's own keys, read back out of the Hyprland bindings it just
  // fetched rather than hardcoded, so rebinding them in bindings.lua updates
  // the hint line instead of leaving it lying.
  property string toggleKeys: ""
  property string switchKeys: ""
  property string previousTabKeys: ""

  FontMetrics {
    id: tabFont
    font.family: root.fontFamily
    font.pixelSize: Commons.Style.font.caption
  }

  property string pageUpKeys: ""
  property string pageDownKeys: ""
  property string cycleEdgeKeys: ""
  property string cycleMonitorKeys: ""
  property string widenKeys: ""
  property string narrowKeys: ""
  property string resetSizeKeys: ""
  property string chordKeys: ""
  property string groupKeys: ""
  property string highlightKeys: ""
  property string pagingHintKeys: ""
  property string helpKeys: ""
  property string keyReferenceKeys: ""
  property string searchKeys: ""
  property string keepTabKeys: ""
  property string updateAppKeysKeys: ""
  property string customizeWithAgentKeys: ""
  property string manualKeys: ""
  property string configureKeys: ""
  property string transparencyKeys: ""
  property var boundRightModifiers: ({})
  property var boundRightModifierActions: ({})
  readonly property var sheetHints: [
    { "keys": toggleKeys, "label": "Toggle Cheatsheet", "action": dockEdge !== "" ? "close" : "" },
    { "keys": searchKeys, "label": "Search Cheatsheet", "search": true, "action": "search" },
    { "keys": dockEdge !== "" ? cycleEdgeKeys : "", "label": "Position", "action": dockEdge !== "" ? "cycleEdge" : "" },
    { "keys": dockEdge !== "" && cycleMonitorEnabled ? cycleMonitorKeys : "", "label": "Next Monitor", "action": dockEdge !== "" && cycleMonitorEnabled ? "cycleMonitor" : "" },
    { "keys": dockEdge !== "" ? widenKeys : "", "label": horizontal ? "Taller Cheatsheet" : "Wider Cheatsheet", "action": dockEdge !== "" ? "widen" : "" },
    { "keys": dockEdge !== "" ? narrowKeys : "", "label": horizontal ? "Shorter Cheatsheet" : "Narrower Cheatsheet", "action": dockEdge !== "" ? "narrow" : "" },
    { "keys": dockEdge !== "" ? resetSizeKeys : "", "label": "Reset Size", "action": dockEdge !== "" ? "resetSize" : "" },
    { "keys": tabs.length > 1 ? switchKeys : "", "label": "Next Cheatsheet Tab", "nextTab": true, "action": "nextTab" },
    { "keys": tabs.length > 1 ? previousTabKeys : "", "label": "Prev Cheatsheet Tab", "previousTab": true, "action": "previousTab" },
    { "keys": pageDownKeys, "label": "Page Down", "action": "pageDown" },
    { "keys": pageUpKeys, "label": "Page Up", "action": "pageUp" },
    { "keys": dockEdge !== "" ? pagingHintKeys : "", "pagingHints": true, "action": "pagingHints" },
    { "keys": keepTabKeys, "label": keepSelectedTab ? "Follow App Focus" : "Keep Tab on Switch", "keepTab": true, "action": "keepTab" },
    { "keys": chordKeys, "label": allChords ? "Show Most Common Chord" : "Show All Chords", "chords": true, "action": "chords" },
    { "keys": groupKeys, "label": ungroupedOptions ? "Group Options" : "Ungroup Options", "grouping": true, "action": "grouping" },
    { "keys": dockEdge !== "" ? highlightKeys : "", "label": highlightPressedKeys ? "Stop Highlighting" : "Highlight Keys", "highlight": dockEdge !== "", "action": dockEdge !== "" ? "highlight" : "" },
    { "keys": dockEdge !== "" ? keyReferenceKeys : "", "label": keyReferenceVisible ? "Hide Key Reference" : "Show Key Reference", "keyReference": true, "action": "keyReference" },
    { "keys": dockEdge !== "" ? helpKeys : "", "label": "Hide Cheatsheet Guide", "action": "help" },
    { "keys": dockEdge !== "" ? transparencyKeys : "", "label": "Toggle Transparency", "transparency": dockEdge !== "", "action": dockEdge !== "" ? "transparency" : "" },
    { "keys": dockEdge !== "" ? (customizeWithAgentKeys !== "" ? customizeWithAgentKeys : updateAppKeysKeys) : "", "label": status === "pending" ? "Updating Keys…" : "Customize with Agent", "agentCustomize": dockEdge !== "", "action": dockEdge !== "" && status !== "pending" ? "customizeWithAgent" : "" },
    { "keys": dockEdge !== "" ? manualKeys : "", "label": "Cheatsheet Manual", "manualLink": true, "action": "cheatsheetManual" },
    { "keys": dockEdge !== "" ? configureKeys : "", "label": "Configure Cheatsheet", "configureEntry": dockEdge !== "", "action": dockEdge !== "" ? "configure" : "" }
  ]
  readonly property var filteredSheetHints: {
    if (!searching || searchQuery.trim() === "")
      return sheetHints;
    var rows = [];
    for (var i = 0; i < sheetHints.length; i++) {
      var item = sheetHints[i];
      var action = item.pagingHints
        ? (root.pagingHintsVisible ? "Hide Paging Hints" : "Show Paging Hints")
        : String(item.label || "");
      rows.push({
        keys: String(item.keys || ""),
        action: action,
        label: action,
        section: "Cheatsheet Guide",
        subgroup: "",
        tab: "Cheatsheet Guide",
        appKey: "",
        shortcut: item
      });
    }
    var matches = Search.search(searchQuery, rows, searchWords, Shortcuts.compactKeys);
    var out = [];
    for (var s = 0; s < matches.length; s++) {
      var list = matches[s].shortcuts || [];
      for (var k = 0; k < list.length; k++)
        out.push(list[k]);
    }
    return out;
  }

  function runSheetHintAction(action) {
    if (action === "close")
      root.closeRequested();
    else if (action === "search")
      root.openSearch();
    else if (action === "cycleEdge")
      root.cycleEdgeRequested();
    else if (action === "cycleMonitor")
      root.cycleMonitorRequested();
    else if (action === "widen")
      root.widenRequested();
    else if (action === "narrow")
      root.narrowRequested();
    else if (action === "resetSize")
      root.resetSizeRequested();
    else if (action === "nextTab")
      root.switchTab();
    else if (action === "previousTab")
      root.previousTab();
    else if (action === "pageDown")
      root.pageDown();
    else if (action === "pageUp")
      root.pageUp();
    else if (action === "pagingHints")
      root.togglePagingHints();
    else if (action === "keepTab")
      root.toggleKeepTab();
    else if (action === "chords")
      root.toggleAllChords();
    else if (action === "grouping")
      root.toggleGrouping();
    else if (action === "highlight")
      root.toggleKeyHighlights();
    else if (action === "keyReference")
      root.toggleKeyReference();
    else if (action === "help")
      root.toggleHelp();
    else if (action === "transparency")
      root.toggleTransparency();
    else if (action === "updateAppKeys")
      root.updateAppKeysWithAgent();
    else if (action === "customizeWithAgent")
      root.customizeWithAgent();
    else if (action === "cheatsheetManual")
      root.openCheatsheetManual();
    else if (action === "configure")
      root.configureRequested();
  }

  function openCheatsheetManual() {
    if (searching)
      closeSearch();
    root.openManualUrl(root.cheatsheetManualUrl);
  }

  function toggleAllChords() {
    root.allChords = !root.allChords;
  }

  function toggleGrouping() {
    root.ungroupedOptions = !root.ungroupedOptions;
  }

  function toggleKeepTab() {
    if (dockEdge !== "")
      root.toggleKeepTabRequested();
    else
      root.keepSelectedTab = !root.keepSelectedTab;
  }

  function toggleTransparency() {
    if (dockEdge !== "")
      root.toggleTransparencyRequested();
    else
      root.transparent = !root.transparent;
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
    if (refreshError !== "")
      return "failed";
    var l = layerAt(tab);
    return l ? String(l.status || "") : "";
  }
  readonly property string errorText: {
    if (refreshError !== "")
      return refreshError;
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
    return l ? Shortcuts.layerName(l, terminalWindowClass) : "No window";
  }
  readonly property var tabs: {
    var names = [];
    for (var i = 0; i < layers.length; i++)
      names.push(Shortcuts.layerName(layers[i], terminalWindowClass));
    return names.concat(globalTabs);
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

  // Look a binding up by the description it carries in bindings.lua. Matching
  // on the description, not the key, is what makes the hints survive a rebind.
  // Search the raw Hyprland sections before groupDesktopBindings() drops
  // "Cheat sheet*" entries from the Desktop tab.
  function keysFor(rawSections, label, fallback) {
    for (var i = 0; i < rawSections.length; i++) {
      var list = rawSections[i].shortcuts || [];
      for (var j = 0; j < list.length; j++) {
        if (String(list[j].action || "") === label)
          return String(list[j].keys || fallback);
      }
    }
    return fallback;
  }

  property var lastProcessedHyprland: null

  function applyCurrent(data, window, paneId, generation) {
    var previousKey = tabKeyAt(tab);
    var changedContext = displayedWindow !== window || displayedPaneId !== paneId;
    refreshError = !data.app && data.status === "failed" ? String(data.error || "Lookup failed") : "";
    terminalWindowClass = String((data.window || {}).class || "");
    var rawHyprland = Array.isArray(data.hyprland) ? data.hyprland : [];
    if (rawHyprland !== lastProcessedHyprland) {
      lastProcessedHyprland = rawHyprland;
      hyprSections = Shortcuts.groupDesktopBindings(rawHyprland);
      toggleKeys = keysFor(rawHyprland, "Cheat sheet", "SUPER CTRL ALT + K");
      switchKeys = keysFor(rawHyprland, "Cheat sheet: next tab", "SUPER CTRL ALT + TAB");
      previousTabKeys = keysFor(rawHyprland, "Cheat sheet: previous tab", "");
      pageUpKeys = keysFor(rawHyprland, "Cheat sheet: page up", "");
      pageDownKeys = keysFor(rawHyprland, "Cheat sheet: page down", "");
      cycleEdgeKeys = keysFor(rawHyprland, "Cheat sheet: cycle edge", "SUPER CTRL ALT + L");
      cycleMonitorKeys = keysFor(rawHyprland, "Cheat sheet: next monitor", "SUPER CTRL ALT SHIFT + L");
      widenKeys = keysFor(rawHyprland, "Cheat sheet: widen", "");
      narrowKeys = keysFor(rawHyprland, "Cheat sheet: narrow", "");
      resetSizeKeys = keysFor(rawHyprland, "Cheat sheet: reset size", "");
      chordKeys = keysFor(rawHyprland, "Cheat sheet: all chords", "SUPER CTRL ALT + O");
      groupKeys = keysFor(rawHyprland, "Cheat sheet: group options", "SUPER CTRL ALT + G");
      highlightKeys = keysFor(rawHyprland, "Cheat sheet: highlight keys", "SUPER CTRL ALT + H");
      pagingHintKeys = keysFor(rawHyprland, "Cheat sheet: toggle paging hints", "");
      helpKeys = keysFor(rawHyprland, "Cheat sheet: show or hide guide", "SUPER CTRL ALT + I");
      keyReferenceKeys = keysFor(rawHyprland, "Cheat sheet: show or hide key reference", "");
      searchKeys = keysFor(rawHyprland, "Cheat sheet: search", "");
      keepTabKeys = keysFor(rawHyprland, "Cheat sheet: keep tab", "");
      updateAppKeysKeys = keysFor(rawHyprland, "Cheat sheet: update app keys", "");
      customizeWithAgentKeys = keysFor(rawHyprland, "Cheat sheet: customize with agent", "");
      manualKeys = keysFor(rawHyprland, "Cheat sheet: open manual", "");
      configureKeys = keysFor(rawHyprland, "Cheat sheet: configure", "");
      transparencyKeys = keysFor(rawHyprland, "Cheat sheet: toggle transparency", "");
      var claimedRight = {};
      var claimedActions = {};
      for (var r = 0; r < rawHyprland.length; r++) {
        var list = rawHyprland[r].shortcuts || [];
        for (var s = 0; s < list.length; s++) {
          var chord = String(list[s].keys || "");
          var actionLabel = String(list[s].action || "").trim();
          if (/\b(?:Ctrl|Control)_R\b/i.test(chord)) {
            claimedRight.ctrl = true;
            if (!claimedActions.ctrl && actionLabel !== "")
              claimedActions.ctrl = actionLabel;
          }
          if (/\bAlt_R\b/i.test(chord)) {
            claimedRight.alt = true;
            if (!claimedActions.alt && actionLabel !== "")
              claimedActions.alt = actionLabel;
          }
          if (/\bISO_Level3_Shift\b/i.test(chord)) {
            claimedRight.altgr = true;
            if (!claimedActions.altgr && actionLabel !== "")
              claimedActions.altgr = actionLabel;
          }
          if (/\bShift_R\b/i.test(chord)) {
            claimedRight.shift = true;
            if (!claimedActions.shift && actionLabel !== "")
              claimedActions.shift = actionLabel;
          }
          if (/\b(?:Super|Meta)_R\b/i.test(chord)) {
            claimedRight["super"] = true;
            if (!claimedActions["super"] && actionLabel !== "")
              claimedActions["super"] = actionLabel;
          }
        }
      }
      boundRightModifiers = claimedRight;
      boundRightModifierActions = claimedActions;
    }
    layers = Response.layers(data);

    TabMemory.prune(shortcutService.windowSource.toplevels.values);
    displayedWindow = window;
    displayedPaneId = paneId;
    displayedGeneration = generation;
    var remembered = TabMemory.recall(window, paneId);
    var tabKeys = [];
    for (var j = 0; j < tabs.length; j++)
      tabKeys.push(tabKeyAt(j));
    var isGlobalPinned = pinnedTabKey !== "" && globalTabs.some(function(name) {
      return name.toLowerCase() === pinnedTabKey;
    });
    var keepKey = (keepSelectedTab || isGlobalPinned) ? pinnedTabKey : "";
    tab = TabMemory.resolveTabIndex(tabKeys, keepKey, remembered, defaultTab(), keepKey !== "");
    if (pinnedTabKey !== "" && tabKeys.indexOf(pinnedTabKey) < 0)
      pinnedTabKey = "";

    rebuild();
    if (previousKey !== tabKeyAt(tab) || keepAtStart || (keepKey === "" && changedContext))
      scrollToStart();
  }

  function tabKeyAt(index) {
    if (index >= layers.length && index < tabs.length)
      return globalTabs[index - layers.length].toLowerCase();
    var layer = layerAt(index);
    return layer && layer.app ? String(layer.app.key || "") : "";
  }

  // An app with no stored shortcuts — or one still being looked up — would
  // leave an empty column, so fall through to the next tab that has something.
  function defaultTab() {
    for (var i = 0; i < layers.length; i++)
      if (layers[i].sections.length > 0 || layers[i].status === "pending" || layers[i].status === "failed")
        return i;
    return layers.length;
  }

  function setTab(index) {
    tab = (index + tabs.length) % tabs.length;
    if (displayedWindow === shortcutService.windowSource.activeToplevel && displayedGeneration === shortcutService.contextGeneration) {
      pinnedTabKey = tabKeyAt(tab);
      TabMemory.remember(displayedWindow, displayedPaneId, pinnedTabKey);
    }
    scrollToStart();
    rebuild();
  }

  // Driven from a Hyprland bind through the shell IPC. The rail never takes
  // keyboard focus, so a global bind is the only way it can hear a keypress.
  // The mouse wheel still works directly — the surface masks no pointer input.
  function switchTab() {
    setTab(tab + 1);
  }

  function previousTab() {
    setTab(tab - 1);
  }

  // Leave a little overlap between pages so a shortcut never falls in the seam.
  function pageBy(direction) {
    keepAtStart = false;
    var view = horizontal ? horizontalList : list;
    view.contentY = Paging.pagePosition(view, direction, horizontal, Commons.Style.space(40), horizontal ? undefined : railStartY);
  }

  function pageUp() {
    pageBy(-1);
  }
  function pageDown() {
    pageBy(1);
  }

  function updateAppKeysWithAgent() {
    customizeWithAgent();
  }

  function customizeWithAgent() {
    if (searching)
      closeSearch();
    var hasNoShortcuts = showingApp && app && (status === "missing" || status === "failed" || appSections.length === 0);
    if (hasNoShortcuts) {
      if (status !== "pending" && typeof shortcutService.interactiveUpdate === "function")
        shortcutService.interactiveUpdate(String(app.key || ""));
      return;
    }
    var key = showingApp && app ? String(app.key || "") : "";
    if (typeof shortcutService.interactiveCustomize === "function")
      shortcutService.interactiveCustomize(key);
  }

  readonly property string currentAppDocsUrl: showingApp && layers[tab] ? String(layers[tab].docsUrl || "") : ""

  function rebuild() {
    if (searching && searchQuery.trim() !== "") {
      sections = searchSections();
      return;
    }
    var linkResolver = !showingApp
      ? ManualLinks
      : (currentAppDocsUrl !== ""
        ? {
            manualLinkForSection: function() {
              return { url: currentAppDocsUrl, topic: String(app ? app.name : "App") + " docs" };
            },
            manualLinkFor: function() { return null; }
          }
        : null);
    sections = Labels.displaySections(Shortcuts.buildSections(showingApp ? appSections : hyprSections.filter(group => (group.tab || "Desktop") === currentTabName), {
      appKey: showingApp && app ? String(app.key || "") : "",
      hideXf86Keys: hideXf86Keys,
      allChords: allChords,
      ungrouped: ungroupedOptions
    }), linkResolver);
  }

  // Bottom and top sheets share one measured row height so a gap toggle,
  // which resizes the sheet, cannot leave wrapped lines overlapping.
  readonly property int packedSpacing: Commons.Style.space(10)
  readonly property int packedRowSpacing: Commons.Style.space(2)
  readonly property real columnBudgetHeight: Math.max(0, horizontalList.height - horizontalList.firstPageInset - 2 * sectionPadding - 2)
  readonly property int entriesPerColumn: horizontal && horizontalList.height > 0 && measureRow.implicitHeight > 0
    ? Columns.columnEntryLimit(columnBudgetHeight, Math.ceil(measureRow.implicitHeight), packedRowSpacing) : 0
  readonly property var flowColumns: entriesPerColumn > 0 ? Columns.splitColumns(sections, entriesPerColumn, {
    budget: columnBudgetHeight,
    rowHeight: Math.ceil(measureRow.implicitHeight),
    choiceRowHeight: Math.ceil(Math.max(measureRow.implicitHeight + 2 * measureChoiceRow.chordPadding, measureChoiceRow.implicitHeight)),
    rowSpacing: packedRowSpacing,
    subgroupPadding: Commons.Style.space(10)
  }) : []
  property var flowFrames: []
  property int pageCount: 1
  readonly property int horizontalFontSize: Commons.Style.font.caption
  readonly property int horizontalSymbolSize: Commons.Style.font.caption + Commons.Style.space(2)
  readonly property int horizontalReturnSize: Commons.Style.font.caption + Commons.Style.space(4)
  readonly property int sectionPadding: Commons.Style.space(4)

  function reflowColumns() {
    if (!horizontal || flowRepeater.count !== root.flowColumns.length)
      return;
    var pageHeight = horizontalList.height;
    var guidePages = horizontalList.guidePages;
    var firstPageInset = horizontalList.firstPageInset;
    function pageY(page) {
      return (guidePages + page) * pageHeight + (page === 0 ? firstPageInset : 0);
    }
    var widths = [];
    for (var i = 0; i < flowRepeater.count; i++) {
      var item = flowRepeater.itemAt(i);
      var measured = item ? item.contentWidth : 1;
      widths.push(measured + 2 * sectionPadding);
    }
    var packed = Columns.packPages(widths, horizontalList.width, root.packedSpacing,
      root.flowColumns.map(function(column) { return column.section; }));
    var nextPages = Math.max(1, packed.pages.length);
    if (root.pageCount !== nextPages)
      root.pageCount = nextPages;
    for (var j = 0; j < flowRepeater.count; j++) {
      var column = flowRepeater.itemAt(j);
      var place = packed.places[j];
      if (!column || !place)
        continue;
      if (column.x !== place.x)
        column.x = place.x;
      var nextY = pageY(place.page);
      if (column.y !== nextY)
        column.y = nextY;
      if (column.width !== place.width)
        column.width = place.width;
    }
    root.flowFrames = packed.frames.map(function(frame) {
      frame.y = pageY(frame.page);
      return frame;
    });
    Qt.callLater(root.snapHorizontalPage);
  }

  function snapHorizontalPage() {
    var view = horizontalList;
    var page = view.height;
    if (!(page > 0))
      return;
    var origin = Number(view.originY || 0);
    var maxY = origin + Math.max(0, view.contentHeight - page);
    var snapped = origin + Math.round((view.contentY - origin) / page) * page;
    if (snapped < origin)
      snapped = origin;
    if (snapped > maxY)
      snapped = maxY;
    if (Math.abs(snapped - view.contentY) > 0.5)
      view.contentY = snapped;
  }

  onFlowColumnsChanged: Qt.callLater(root.reflowColumns)

  function statusText() {
    if (searching && searchQuery.trim() !== "")
      return sections.length === 0 && filteredSheetHints.length === 0 ? "No matches" : "";
    if (loading)
      return "Reading…";
    if (status === "pending")
      return "Looking up shortcuts…";
    if (status === "failed")
      return errorText !== "" ? errorText : "Lookup failed";
    if (!showingApp)
      return sections.length === 0 ? "No bindings found" : "";
    if (!app)
      return "Nothing focused";
    if (status === "missing") {
      var agentKey = customizeWithAgentKeys !== "" ? customizeWithAgentKeys : updateAppKeysKeys;
      return agentKey !== ""
        ? "No shortcuts yet — press " + Shortcuts.compactKeys(agentKey, root.effectiveLayoutFamily) + " to add with agent"
        : "No shortcuts stored yet";
    }
    var key = String(app.key || "");
    if (app.kind === "web")
      return "Web app · " + key.replace(/^web:/, "");
    if (app.kind === "tui")
      return "In terminal · " + key.replace(/^tui:/, "");
    return "Application";
  }

  function refresh() {
    if (active)
      shortcutService.refresh();
  }

  function syncSnapshot() {
    var service = shortcutService;
    if (active && service.snapshotIsCurrent())
      applyCurrent(service.snapshot.data, service.snapshot.window, service.snapshot.paneId, service.snapshot.generation);
  }

  Component.onCompleted: {
    shortcutService.setActive(root, active);
    syncSnapshot();
  }
  Component.onDestruction: shortcutService.setActive(root, false)
  onDockEdgeChanged: scrollReset.restart()
  onActiveChanged: {
    if (!active)
      closeSearch();
    scrollReset.restart();
    shortcutService.setActive(root, active);
    syncSnapshot();
  }

  Connections {
    target: shortcutService
    function onSnapshotChanged() { root.syncSnapshot(); }
    function onGenerationSynced(gen) {
      if (!root.active)
        return;
      if (root.shortcutService.snapshot !== null && root.displayedWindow === null && root.layers.length === 0)
        root.syncSnapshot();
      else
        root.displayedGeneration = gen;
    }
  }

  // ---- view ------------------------------------------------------------------

  ShortcutRow {
    id: measureRow
    visible: false
    width: 800
    sizeToText: true
    keys: "SUPER + CTRL + ALT + K"
    action: "Window gaps"
    foreground: root.foreground
    fontFamily: root.fontFamily
    keyFontFamily: Commons.Style.font.monoFamily || root.fontFamily
    fontSize: root.horizontalFontSize
    symbolSize: root.horizontalSymbolSize
    returnSize: root.horizontalReturnSize
    returnOffset: Commons.Style.space(2)
    keyHorizontalPadding: Commons.Style.space(8)
    keyVerticalPadding: Commons.Style.space(2)
    actionGap: Commons.Style.space(5)
  }

  ShortcutRow {
    id: measureChoiceRow
    opacity: 0
    enabled: false
    x: -10000
    width: 800
    sizeToText: true
    keys: "CTRL + (XF86KbdBrightnessDown / XF86KbdBrightnessUp)"
    action: "Keyboard brightness"
    foreground: root.foreground
    fontFamily: root.fontFamily
    keyFontFamily: Commons.Style.font.monoFamily || root.fontFamily
    fontSize: root.horizontalFontSize
    symbolSize: root.horizontalSymbolSize
    returnSize: root.horizontalReturnSize
    returnOffset: Commons.Style.space(2)
    keyHorizontalPadding: Commons.Style.space(8)
    keyVerticalPadding: Commons.Style.space(2)
    actionGap: Commons.Style.space(5)
  }

  component HeaderGroup: Rectangle {
    id: group
    default property alias contents: entries.data
    required property string title
    property real maxWidth: 0
    property bool gridColumns: false
    readonly property real horizontalPadding: Commons.Style.space(8)
    readonly property real verticalPadding: Commons.Style.space(2)
    readonly property real titleGap: Commons.Style.space(10)
    readonly property real titleReserved: root.horizontal ? Math.ceil(groupTitle.implicitWidth + titleGap) : 0
    readonly property real contentMaxWidth: Math.max(0, group.maxWidth - 2 * horizontalPadding - titleReserved)
    readonly property bool overflows: {
      if (!gridColumns || !root.horizontal || contentMaxWidth <= 0)
        return false;
      var naturalSpacing = Commons.Style.space(10);
      var total = 0;
      var count = 0;
      for (var child of entries.children) {
        if (child.visible && child.naturalWidth > 0) {
          total += (count > 0 ? naturalSpacing : 0) + child.naturalWidth;
          count++;
        }
      }
      return total > contentMaxWidth;
    }
    readonly property real cellWidth: {
      if (!overflows)
        return 0;
      var widest = 0;
      for (var child of entries.children) {
        if (child.visible && child.naturalWidth > widest)
          widest = child.naturalWidth;
      }
      return widest > 0 ? Math.ceil(widest + Commons.Style.space(8)) : 0;
    }

    implicitWidth: {
      var chrome = 2 * horizontalPadding + titleReserved;
      if (root.horizontal && group.gridColumns && group.cellWidth > 0 && contentMaxWidth > 0) {
        var count = 0;
        for (var c of entries.children) {
          if (c.visible && c.naturalWidth > 0)
            count++;
        }
        if (count === 0)
          return Math.ceil(chrome);
        var gridSpacing = Commons.Style.space(3);
        var maxCols = Math.max(1, Math.floor((contentMaxWidth + gridSpacing) / (group.cellWidth + gridSpacing)));
        var rowCount = Math.ceil(count / maxCols);
        var balancedCols = Math.min(count, Math.ceil(count / rowCount));
        var gridW = balancedCols * group.cellWidth + Math.max(0, balancedCols - 1) * gridSpacing;
        return Math.ceil(chrome + gridW);
      }
      var widths = [];
      for (var child of entries.children) {
        if (child.visible && child.naturalWidth > 0)
          widths.push(child.naturalWidth);
      }
      if (widths.length === 0)
        return Math.ceil(chrome);
      if (root.horizontal && contentMaxWidth > 0)
        return Math.ceil(chrome + WindowChrome.balancedFlowWidth(widths, contentMaxWidth, entries.spacing));
      var total = chrome;
      for (var i = 0; i < widths.length; i++)
        total += widths[i];
      return Math.ceil(total + Math.max(0, widths.length - 1) * entries.spacing);
    }
    implicitHeight: Math.max(groupTitle.y + groupTitle.height + verticalPadding, entries.y + entries.implicitHeight)
    radius: Math.min(Commons.Style.cornerRadius, Commons.Style.space(5))
    color: "transparent"
    border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.24)
    border.width: 1

    Text {
      id: groupTitle
      objectName: "headerGroupTitle"
      x: group.horizontalPadding
      y: group.verticalPadding
      width: root.horizontal ? implicitWidth : Math.max(0, group.width - 2 * group.horizontalPadding)
      height: root.horizontal ? Math.max(implicitHeight, Commons.Style.font.caption + Commons.Style.space(10)) : implicitHeight
      verticalAlignment: Text.AlignVCenter
      textFormat: Text.PlainText
      text: group.title.toUpperCase()
      color: root.accent
      font.family: root.fontFamily
      font.pixelSize: Commons.Style.font.caption
      font.bold: true
    }

    Flow {
      id: entries
      objectName: "headerGroupEntries"
      readonly property real availableWidth: Math.max(0, width - leftPadding - rightPadding)
      x: group.horizontalPadding + group.titleReserved
      y: root.horizontal ? 0 : groupTitle.y + groupTitle.height + Commons.Style.space(3)
      width: Math.max(0, group.width - x - group.horizontalPadding)
      leftPadding: 0
      rightPadding: 0
      topPadding: root.horizontal ? group.verticalPadding : 0
      bottomPadding: group.verticalPadding
      spacing: Commons.Style.space(root.horizontal ? (group.overflows ? 3 : 10) : 3)
    }
  }

  component PagingHint: Item {
    id: pagingHint
    required property bool above
    readonly property string keys: above ? root.pageUpKeys : root.pageDownKeys
    width: hintRow.width + Commons.Style.space(10)
    height: hintRow.height + Commons.Style.space(4)
    z: 2

    Rectangle {
      anchors.fill: parent
      radius: Commons.Style.cornerRadius > 0 ? height / 2 : 2
      color: Commons.Color.background
      border.width: 1
      border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.28)
    }

    Row {
      id: hintRow
      x: Commons.Style.space(5)
      y: Commons.Style.space(2)
      width: implicitWidth
      height: implicitHeight
      spacing: Commons.Style.space(4)

      Text {
        anchors.verticalCenter: parent.verticalCenter
        text: pagingHint.above ? "▴" : "▾"
        textFormat: Text.PlainText
        color: root.accent
        font.family: root.fontFamily
        font.pixelSize: root.horizontalFontSize
      }

      KeyCombo {
        objectName: "pagingHintKeys"
        anchors.verticalCenter: parent.verticalCenter
        visible: pagingHint.keys !== ""
        pressedKeys: root.effectivePressedKeys
        pressedColor: root.partialPressedColor
        chordPressedColor: root.chordAccent
        text: Shortcuts.compactKeys(pagingHint.keys, root.effectiveLayoutFamily)
        color: root.foreground
        fontFamily: Commons.Style.font.monoFamily || root.fontFamily
        fontSize: root.horizontalFontSize
        symbolSize: root.horizontalSymbolSize
        returnSize: root.horizontalReturnSize
      }

      Text {
        anchors.verticalCenter: parent.verticalCenter
        text: pagingHint.above ? "more above" : "more below"
        textFormat: Text.PlainText
        color: root.foreground
        font.family: root.fontFamily
        font.pixelSize: root.horizontalFontSize
      }
    }

    MouseArea {
      anchors.fill: parent
      cursorShape: Qt.PointingHandCursor
      onClicked: root.pageBy(pagingHint.above ? -1 : 1)
    }
  }

  Column {
    id: helpBoxes
    parent: root.horizontal ? horizontalList.contentItem : list.headerItem
    width: root.width
    height: implicitHeight
    spacing: root.horizontal ? Commons.Style.space(2) : Commons.Style.spacing.sm

      HeaderGroup {
        objectName: "keyReference"
        visible: root.keyReferenceVisible
        title: "Key reference"
        maxWidth: parent.width
        width: root.horizontal ? Math.min(parent.width, implicitWidth) : parent.width

        KeyLegend {
          objectName: "keyLegend"
          readonly property real naturalWidth: implicitWidth
          pressedKeys: root.effectivePressedKeys
          pressedColor: root.accent
          boundRightModifiers: root.boundRightModifiers
          boundRightModifierActions: root.boundRightModifierActions
          tooltipBackground: Commons.Color.tooltip ? Commons.Color.tooltip.background : Commons.Color.menu.background
          tooltipForeground: Commons.Color.tooltip ? Commons.Color.tooltip.text : root.foreground
          tooltipBorder: Commons.Color.tooltip ? Commons.Color.tooltip.border : root.accent
          width: root.horizontal ? Math.min(parent.availableWidth, implicitWidth) : parent.availableWidth
          color: root.foreground
          opacity: 0.7
          fontFamily: root.fontFamily
          fontSize: Commons.Style.font.caption
        }
      }

      HeaderGroup {
        id: panelCommandsGroup
        objectName: "panelCommands"
        visible: root.helpVisible && root.filteredSheetHints.length > 0
        title: "Cheatsheet Guide"
        gridColumns: true
        maxWidth: parent.width
        width: root.horizontal ? Math.min(parent.width, implicitWidth) : parent.width

        Repeater {
          model: root.helpVisible ? root.filteredSheetHints : []
          delegate: Item {
            required property var modelData
            readonly property real labelGap: Commons.Style.space(4)
            readonly property bool chords: modelData.chords === true
            readonly property bool grouping: modelData.grouping === true
            readonly property bool options: chords || grouping
            readonly property bool highlight: modelData.highlight === true
            readonly property bool nextTab: modelData.nextTab === true
            readonly property bool previousTab: modelData.previousTab === true
            readonly property bool pagingHints: modelData.pagingHints === true
            readonly property bool keepTab: modelData.keepTab === true
            readonly property bool searchEntry: modelData.search === true
            readonly property bool keyReferenceEntry: modelData.keyReference === true
            readonly property bool transparencyEntry: modelData.transparency === true
            readonly property bool agentUpdate: modelData.agentUpdate === true
            readonly property bool agentCustomize: modelData.agentCustomize === true
            readonly property bool manualLinkEntry: modelData.manualLink === true
            readonly property bool configureEntry: modelData.configureEntry === true
            readonly property bool hasKeys: hintKeys.text !== ""
            readonly property real naturalWidth: hintLabel.implicitWidth + (hasKeys ? hintKeys.implicitWidth + labelGap : 0)
            objectName: agentUpdate ? "agentUpdateEntry" : agentCustomize ? "agentCustomizeEntry" : manualLinkEntry ? "cheatsheetManualEntry" : configureEntry ? "configureEntry" : ""
            visible: options || highlight || pagingHints || keepTab || searchEntry || keyReferenceEntry || transparencyEntry || agentUpdate || agentCustomize || manualLinkEntry || configureEntry || hasKeys
            width: root.horizontal
              ? Math.min(parent.availableWidth, panelCommandsGroup.cellWidth > 0 ? panelCommandsGroup.cellWidth : naturalWidth)
              : parent.availableWidth
            height: Math.max(hintKeys.implicitHeight, hintLabel.implicitHeight)

            KeyCombo {
              id: hintKeys
              visible: text !== ""
              pressedKeys: root.effectivePressedKeys
              pressedColor: root.partialPressedColor
              chordPressedColor: root.chordAccent
              anchors.verticalCenter: parent.verticalCenter
              text: Shortcuts.compactKeys(parent.modelData.keys, root.effectiveLayoutFamily)
              color: root.foreground
              opacity: 0.7
              fontFamily: Commons.Style.font.monoFamily || root.fontFamily
              fontSize: Commons.Style.font.caption
              symbolSize: Commons.Style.font.caption + Commons.Style.space(2)
              returnSize: Commons.Style.font.caption + Commons.Style.space(4)
              showKeyTooltips: root.keyHoverTooltips
              tooltipBackground: Commons.Color.tooltip ? Commons.Color.tooltip.background : Commons.Color.menu.background
              tooltipForeground: Commons.Color.tooltip ? Commons.Color.tooltip.text : root.foreground
              tooltipBorder: Commons.Color.tooltip ? Commons.Color.tooltip.border : root.accent
            }

            Text {
              id: hintLabel
              anchors.left: parent.hasKeys ? hintKeys.right : parent.left
              anchors.leftMargin: parent.hasKeys ? parent.labelGap : 0
              anchors.right: parent.right
              anchors.verticalCenter: parent.verticalCenter
              textFormat: Text.PlainText
              text: parent.pagingHints ? (root.pagingHintsVisible ? "Hide Paging Hints" : "Show Paging Hints")
                : String(parent.modelData.label)
              color: (parent.manualLinkEntry || parent.configureEntry) && hintMouse.containsMouse ? root.accent : root.foreground
              opacity: (parent.manualLinkEntry || parent.configureEntry) && hintMouse.containsMouse ? 1.0 : 0.65
              font.family: root.fontFamily
              font.pixelSize: Commons.Style.font.caption
              font.underline: (parent.manualLinkEntry || parent.configureEntry) && hintMouse.containsMouse
              horizontalAlignment: root.horizontal ? Text.AlignLeft : Text.AlignRight
              wrapMode: root.horizontal ? Text.NoWrap : Text.WordWrap
              maximumLineCount: wrapMode === Text.WordWrap ? 2 : 1
              elide: Text.ElideRight
            }

            MouseArea {
              id: hintMouse
              objectName: parent.pagingHints ? "pagingHintToggle" : ""
              anchors.fill: parent
              readonly property string hintAction: String(parent.modelData.action || "")
              enabled: hintAction !== ""
              hoverEnabled: parent.manualLinkEntry || parent.configureEntry
              cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
              onClicked: root.runSheetHintAction(hintAction)
            }

            ToolTip {
              visible: parent.manualLinkEntry && hintMouse.containsMouse
              delay: 300
              text: root.cheatsheetManualUrl
              padding: 0
              background: Rectangle {
                color: Commons.Color.tooltip ? Commons.Color.tooltip.background : Commons.Color.menu.background
                border.color: root.accent
                border.width: 1
                radius: 4
              }
              contentItem: Text {
                text: root.cheatsheetManualUrl
                textFormat: Text.PlainText
                color: Commons.Color.tooltip ? Commons.Color.tooltip.text : root.foreground
                font.family: root.fontFamily
                font.pixelSize: Commons.Style.font.caption
                padding: 6
              }
            }
          }
        }
      }

      Item {
        objectName: "restoreGuideHint"
        visible: !root.helpVisible
        width: Math.min(parent.width,
          (root.helpKeys !== "" ? restoreKeys.implicitWidth + Commons.Style.space(4) : 0) + restoreLabel.implicitWidth)
        height: Math.max(restoreKeys.visible ? restoreKeys.implicitHeight : 0, restoreLabel.implicitHeight)

        KeyCombo {
          id: restoreKeys
          visible: root.helpKeys !== ""
          anchors.verticalCenter: parent.verticalCenter
          width: Math.min(implicitWidth, parent.width)
          text: Shortcuts.compactKeys(root.helpKeys, root.effectiveLayoutFamily)
          color: root.foreground
          opacity: 0.7
          pressedKeys: root.effectivePressedKeys
          pressedColor: root.partialPressedColor
          chordPressedColor: root.chordAccent
          fontFamily: Commons.Style.font.monoFamily || root.fontFamily
          fontSize: Commons.Style.font.caption
          symbolSize: Commons.Style.font.caption + Commons.Style.space(2)
          returnSize: Commons.Style.font.caption + Commons.Style.space(4)
        }

        Text {
          id: restoreLabel
          anchors.left: restoreKeys.visible ? restoreKeys.right : parent.left
          anchors.leftMargin: restoreKeys.visible ? Commons.Style.space(4) : 0
          anchors.right: parent.right
          anchors.verticalCenter: parent.verticalCenter
          text: "Show Cheatsheet Guide"
          textFormat: Text.PlainText
          color: root.foreground
          opacity: 0.65
          font.family: root.fontFamily
          font.pixelSize: Commons.Style.font.caption
          elide: Text.ElideRight
        }

        MouseArea {
          anchors.fill: parent
          cursorShape: Qt.PointingHandCursor
          onClicked: root.toggleHelp()
        }
      }
  }

  Column {
    anchors.fill: parent
    spacing: root.horizontal ? Commons.Style.space(2) : Commons.Style.spacing.sm

    Rectangle {
      objectName: "searchBox"
      visible: root.searching
      width: parent.width
      height: searchField.implicitHeight + Commons.Style.space(10)
      radius: Commons.Style.cornerRadius > 0 ? Commons.Style.space(6) : 0
      color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
      border.width: 1
      border.color: root.accent

      TextInput {
        id: searchField
        objectName: "searchField"
        anchors.verticalCenter: parent.verticalCenter
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.leftMargin: Commons.Style.space(8)
        anchors.rightMargin: Commons.Style.space(8)
        clip: true
        color: root.foreground
        selectionColor: root.accent
        font.family: root.fontFamily
        font.pixelSize: Commons.Style.font.caption + Commons.Style.space(2)
        onTextChanged: {
          root.searchQuery = text;
          root.rebuild();
          root.scrollToStart();
        }
        Keys.onPressed: function (event) {
          if (root.searchKey(event.key))
            event.accepted = true;
        }

        Text {
          visible: searchField.text === ""
          anchors.verticalCenter: parent.verticalCenter
          textFormat: Text.PlainText
          text: "Search shortcuts, keys or words"
          color: root.foreground
          opacity: 0.45
          font: searchField.font
          elide: Text.ElideRight
          width: parent.width
        }
      }
    }

    Item {
      id: appTabs
      objectName: "appTabs"
      visible: !root.searching
      width: parent.width
      height: rowCount * tabHeight + Math.max(0, rowCount - 1) * gap

      readonly property real gap: Commons.Style.space(4)
      readonly property real groupGap: Commons.Style.space(12)
      readonly property real tabHeight: Math.max(Commons.Style.space(22),
        Commons.Style.font.caption + Commons.Style.space(10))
      readonly property real preferredWidth: {
        var widest = 0;
        for (var name of root.tabs)
          widest = Math.max(widest, tabFont.advanceWidth(name));
        var maxCap = root.horizontal ? Commons.Style.space(260) : Commons.Style.space(200);
        return Math.min(maxCap, Math.ceil(widest + Commons.Style.space(16)));
      }
      readonly property int appCount: root.layers.length
      readonly property var appNaturalWidths: {
        var maxCap = root.horizontal ? Commons.Style.space(260) : Commons.Style.space(200);
        var widths = [];
        for (var i = 0; i < appCount; i++)
          widths.push(Math.min(maxCap, Math.ceil(tabFont.advanceWidth(root.tabs[i] || "") + Commons.Style.space(16))));
        return widths;
      }
      readonly property var globalNaturalWidths: {
        var widths = [];
        for (var i = 0; i < root.globalTabs.length; i++)
          widths.push(Math.ceil(tabFont.advanceWidth(root.globalTabs[i] || "") + Commons.Style.space(16)));
        return widths;
      }
      readonly property var tabLayout: WindowChrome.layoutTabBar(appNaturalWidths, globalNaturalWidths, width, gap, {
        groupGap: groupGap,
        maxAppPerRow: root.horizontal ? Math.max(1, appCount) : 3,
        maxGlobalPerRow: root.globalTabs.length,
        expandToFit: !root.horizontal,
        preferredGlobalWidth: root.horizontal ? preferredWidth : width
      })
      readonly property bool singleRow: tabLayout.singleRow
      readonly property int appRows: tabLayout.appRows
      readonly property int rowCount: tabLayout.rows
      readonly property int globalCount: root.globalTabs.length
      readonly property int globalPerRow: tabLayout.globalPerRow
      readonly property real firstRowRight: tabLayout.firstRowRight

      Rectangle {
        objectName: "appTabDivider"
        visible: appTabs.singleRow && appTabs.tabLayout.dividerX >= 0
        x: appTabs.tabLayout.dividerX
        y: Math.round(appTabs.tabHeight * 0.2)
        width: 1
        height: Math.round(appTabs.tabHeight * 0.6)
        color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.22)
      }

      Repeater {
        model: root.tabs
        delegate: Rectangle {
          objectName: "appTab"
          required property var modelData
          required property int index
          readonly property var placement: appTabs.tabLayout.placements[index]
            ? appTabs.tabLayout.placements[index]
            : ({ row: 0, col: 0, x: 0, width: 0 })
          x: placement.x
          y: placement.row * (height + appTabs.gap)
          width: placement.width
          height: appTabs.tabHeight
          radius: Commons.Style.cornerRadius > 0 ? height / 2 : 0
          clip: true
          color: root.tab === index ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.22) : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
          border.width: root.tab === index ? 1 : 0
          border.color: root.accent

          Text {
            anchors.centerIn: parent
            width: Math.max(0, parent.width - Commons.Style.space(8))
            textFormat: Text.PlainText
            text: String(parent.modelData)
            color: root.foreground
            opacity: root.tab === parent.index ? 1.0 : 0.6
            font.family: root.fontFamily
            font.pixelSize: Commons.Style.font.caption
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

    Item {
      id: appContextSlot
      visible: !root.horizontal || root.searching
      width: parent.width
      height: visible ? appContextBox.height : 0
    }

    Item {
      id: appContextBox
      readonly property bool besideTabs: root.horizontal && !root.searching
      readonly property real availableWidth: besideTabs
        ? Math.max(0, appTabs.width - appTabs.firstRowRight - appTabs.gap)
        : appContextSlot.width
      parent: besideTabs ? appTabs : appContextSlot
      x: besideTabs ? Math.max(appTabs.firstRowRight + appTabs.gap, appTabs.width - width) : 0
      y: besideTabs ? Math.max(0, (appTabs.tabHeight - height) / 2) : 0
      width: Math.min(
        availableWidth,
        (statusLabel.visible ? statusLabel.implicitWidth : 0) +
        (appDocsLink.visible ? appDocsLink.implicitWidth + (statusLabel.visible ? appDetails.spacing : 0) : 0)
      )
      height: appDetails.implicitHeight

      MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: function (mouse) {
          if (mouse.button === Qt.RightButton)
            root.customizeWithAgent();
          else
            root.switchTab();
        }
      }

      Flow {
        id: appDetails
        width: parent.width
        spacing: Commons.Style.space(6)

        Text {
          id: statusLabel
          objectName: "appContext"
          visible: text !== ""
          width: Math.min(parent.width, implicitWidth)
          verticalAlignment: Text.AlignVCenter
          textFormat: Text.PlainText
          text: root.statusText()
          color: root.status === "failed" ? Commons.Color.urgent : root.foreground
          opacity: root.status === "failed" ? 0.9 : 0.55
          font.family: root.fontFamily
          font.pixelSize: Commons.Style.font.caption
          elide: Text.ElideRight
          wrapMode: root.horizontal ? Text.NoWrap : Text.WordWrap
          maximumLineCount: root.horizontal ? 1 : 2
        }

        Text {
          id: appDocsLink
          objectName: "appDocsLink"
          visible: root.currentAppDocsUrl !== ""
          verticalAlignment: Text.AlignVCenter
          textFormat: Text.PlainText
          text: "Docs"
          color: appDocsMouse.containsMouse ? root.accent : root.foreground
          opacity: appDocsMouse.containsMouse ? 1.0 : 0.65
          font.family: root.fontFamily
          font.pixelSize: Commons.Style.font.caption
          font.underline: appDocsMouse.containsMouse

          MouseArea {
            id: appDocsMouse
            anchors.fill: parent
            z: 2
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.openManualUrl(root.currentAppDocsUrl)
          }

          ToolTip {
            visible: appDocsMouse.containsMouse && root.currentAppDocsUrl !== ""
            delay: 350
            text: "Open " + String(root.app ? root.app.name : "app") + " docs"
            padding: 0
            background: Rectangle {
              color: Commons.Color.tooltip ? Commons.Color.tooltip.background : Commons.Color.menu.background
              border.color: Commons.Color.tooltip ? Commons.Color.tooltip.border : root.accent
              border.width: 1
              radius: 4
            }
            contentItem: Text {
              text: "Open " + String(root.app ? root.app.name : "app") + " docs"
              textFormat: Text.PlainText
              color: Commons.Color.tooltip ? Commons.Color.tooltip.text : root.foreground
              font.family: root.fontFamily
              font.pixelSize: Commons.Style.font.caption
              padding: 6
            }
          }
        }
      }
    }

    // Compact keys and actions share a row; both wrap in a narrow rail.
    Item {
      id: viewportArea
      width: parent.width
      height: Math.max(0, parent.height - y)
      readonly property real verticalTopBarHeight: !root.horizontal && moreAboveHint.visible
        ? moreAboveHint.height + Commons.Style.space(4) : 0
      readonly property real verticalBottomBarHeight: !root.horizontal && (herdrPaneHelpWrap.visible || moreBelowHint.visible)
        ? Math.max(
            herdrPaneHelpWrap.visible ? herdrPaneHelpWrap.height : 0,
            moreBelowHint.visible ? moreBelowHint.height : 0
          ) + Commons.Style.space(4)
        : 0
      // Keep horizontalList.height invariant with respect to scrollY so paging
      // and arrow-key search scrolling never reflow or snap pages mid-scroll.
      readonly property real horizontalBottomBarHeight: root.horizontal && herdrPaneHelpWrap.visible
        ? herdrPaneHelpWrap.height + Commons.Style.space(4) : 0

      ListView {
        id: list
        objectName: "shortcutList"
        visible: !root.horizontal
        y: viewportArea.verticalTopBarHeight
        width: parent.width
        height: Math.max(0, viewportArea.height - viewportArea.verticalTopBarHeight - viewportArea.verticalBottomBarHeight)
        clip: true
        model: root.horizontal ? [] : root.rows
        onMovementStarted: root.keepAtStart = false
        boundsBehavior: Flickable.StopAtBounds
        header: Item {
          width: list.width
          height: root.horizontal || helpBoxes.height <= 0 ? 0
            : helpBoxes.height + Commons.Style.spacing.sm
        }

        delegate: Item {
          id: rowDelegate
          required property var modelData
          required property int index
          readonly property bool lastInGroup: index + 1 >= root.rows.length || root.rows[index + 1].header
          readonly property real groupGap: lastInGroup ? Commons.Style.space(3) : 0
          // A subgroup's rows share a frame inside the section's border.
          readonly property string subgroup: modelData.header ? "" : String(modelData.subgroup || "")
          readonly property bool lastInSubgroup: subgroup !== "" && (index + 1 >= root.rows.length ||
            root.rows[index + 1].subheader === true || String(root.rows[index + 1].subgroup || "") !== subgroup)
          readonly property real subgroupInset: subgroup !== "" ? Commons.Style.space(4) : 0
          readonly property real tail: groupGap + (lastInSubgroup ? Commons.Style.space(4) : 0)
          width: ListView.view ? ListView.view.width : 0
          height: tail + (modelData.header ? headerLabel.implicitHeight + Commons.Style.space(8)
            : modelData.subheader ? subheaderLabel.implicitHeight + Commons.Style.space(6)
            : rowColumn.implicitHeight + Commons.Style.space(4))

          Item {
            width: parent.width
            height: parent.height - parent.groupGap
            clip: true

            Rectangle {
              width: parent.width
              y: parent.parent.modelData.header ? 0 : -1
              height: parent.height - y + (parent.parent.lastInGroup ? 0 : 1)
              color: "transparent"
              border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.24)
            }
          }

          Text {
            id: headerLabel
            visible: parent.modelData.header
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: root.sectionPadding
            anchors.rightMargin: root.sectionPadding
            anchors.bottom: parent.bottom
            anchors.bottomMargin: Commons.Style.space(2) + parent.groupGap
            textFormat: Text.PlainText
            text: String(parent.modelData.title).toUpperCase()
            color: root.accent
            font.family: root.fontFamily
            font.pixelSize: Commons.Style.font.caption
            font.bold: true
            font.underline: verticalHeaderLinkMouse.containsMouse && String(rowDelegate.modelData.manualUrl || "") !== ""
            elide: Text.ElideRight

            MouseArea {
              id: verticalHeaderLinkMouse
              anchors.fill: parent
              enabled: headerLabel.visible && String(rowDelegate.modelData.manualUrl || "") !== ""
              hoverEnabled: enabled
              cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
              onClicked: root.openManualUrl(String(rowDelegate.modelData.manualUrl || ""))
            }

            ToolTip {
              visible: verticalHeaderLinkMouse.containsMouse && String(rowDelegate.modelData.manualUrl || "") !== ""
              delay: 350
              text: String(rowDelegate.modelData.manualTopic || "") !== ""
                ? "Omarchy manual: " + String(rowDelegate.modelData.manualTopic)
                : "Open Omarchy manual"
              padding: 0
              background: Rectangle {
                color: Commons.Color.tooltip ? Commons.Color.tooltip.background : Commons.Color.menu.background
                border.color: Commons.Color.tooltip ? Commons.Color.tooltip.border : root.accent
                border.width: 1
                radius: 4
              }
              contentItem: Text {
                text: String(rowDelegate.modelData.manualTopic || "") !== ""
                  ? "Omarchy manual: " + String(rowDelegate.modelData.manualTopic)
                  : "Open Omarchy manual"
                textFormat: Text.PlainText
                color: Commons.Color.tooltip ? Commons.Color.tooltip.text : root.foreground
                font.family: root.fontFamily
                font.pixelSize: Commons.Style.font.caption
                padding: 6
              }
            }
          }

          Item {
            objectName: "subgroupFrame"
            visible: parent.subgroup !== ""
            x: Commons.Style.space(2)
            y: parent.modelData.subheader === true ? Commons.Style.space(2) : 0
            width: parent.width - 2 * x
            height: parent.height - parent.groupGap - y - (parent.lastInSubgroup ? Commons.Style.space(2) : 0)
            clip: true

            Rectangle {
              width: parent.width
              y: parent.parent.modelData.subheader === true ? 0 : -1
              height: parent.height - y + (parent.parent.lastInSubgroup ? 0 : 1)
              color: "transparent"
              border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.18)
            }
          }

          Text {
            id: subheaderLabel
            objectName: "subgroupLabel"
            visible: parent.modelData.subheader === true
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: root.sectionPadding + parent.subgroupInset
            anchors.rightMargin: root.sectionPadding + parent.subgroupInset
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: (Commons.Style.space(2) - parent.tail) / 2
            textFormat: Text.PlainText
            text: String(parent.modelData.title)
            color: root.foreground
            opacity: 0.75
            font.family: root.fontFamily
            font.pixelSize: Commons.Style.font.caption
            font.bold: true
            elide: Text.ElideRight
          }

          ShortcutRow {
            id: rowColumn
            pressedKeys: root.effectivePressedKeys
            layoutFamily: root.effectiveLayoutFamily
            pressedColor: root.partialPressedColor
            chordPressedColor: root.chordAccent
            visible: !parent.modelData.header && parent.modelData.subheader !== true
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: root.sectionPadding + parent.subgroupInset
            anchors.rightMargin: root.sectionPadding + parent.subgroupInset
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: -parent.tail / 2
            keys: String(parent.modelData.keys)
            action: String(parent.modelData.action)
            manualUrl: String(parent.modelData.manualUrl || "")
            manualTopic: String(parent.modelData.manualTopic || "")
            foreground: root.foreground
            linkHoverColor: root.accent
            tooltipBackground: Commons.Color.tooltip ? Commons.Color.tooltip.background : Commons.Color.menu.background
            tooltipForeground: Commons.Color.tooltip ? Commons.Color.tooltip.text : root.foreground
            tooltipBorder: Commons.Color.tooltip ? Commons.Color.tooltip.border : root.accent
            showKeyTooltips: root.keyHoverTooltips
            onLinkActivated: function(url) { root.openManualUrl(url); }
            fontFamily: root.fontFamily
            keyFontFamily: Commons.Style.font.monoFamily || root.fontFamily
            fontSize: Commons.Style.font.caption
            symbolSize: Commons.Style.font.caption + Commons.Style.space(2)
            returnSize: Commons.Style.font.caption + Commons.Style.space(4)
            returnOffset: Commons.Style.space(2)
            keyHorizontalPadding: Commons.Style.space(8)
            keyVerticalPadding: Commons.Style.space(4)
            actionGap: Commons.Style.space(5)
          }
        }

        // Empty state doubles as the pending state: a first-time app shows this
        // until the background lookup writes its file.
        Text {
          anchors.centerIn: parent
          width: parent.width - Commons.Style.space(12)
          visible: root.rows.length === 0
          textFormat: Text.PlainText
          text: root.loading || root.status === "pending" ? "…" : (root.tab === 0 && !root.app ? "Focus a window" : "Nothing to show")
          color: root.foreground
          opacity: 0.45
          horizontalAlignment: Text.AlignHCenter
          wrapMode: Text.WordWrap
          font.family: root.fontFamily
          font.pixelSize: Commons.Style.font.caption
        }
      }

      Flickable {
        id: horizontalList
        objectName: "shortcutBlocks"
        visible: root.horizontal
        y: 0
        width: parent.width
        height: Math.max(0, viewportArea.height - viewportArea.horizontalBottomBarHeight)
        clip: true
        contentWidth: width
        contentHeight: flowBoard.height
        flickableDirection: Flickable.VerticalFlick
        onMovementStarted: root.keepAtStart = false
        boundsBehavior: Flickable.StopAtBounds
        readonly property real guideHeight: root.horizontal && helpBoxes.height > 0
          ? helpBoxes.height + Commons.Style.space(2) : 0
        // If the guide leaves too little room on page 1 (less than 45% of the
        // viewport or fewer than 3 shortcut rows), give the guide its own page(s)
        // so subsequent shortcut pages keep the full viewport height instead of
        // shrinking every page to a single 1-row band.
        readonly property real minFirstPageContent: Math.max(
          height * 0.45,
          3 * Math.ceil(measureRow.implicitHeight) + 2 * root.packedRowSpacing + 2 * root.sectionPadding + 2
        )
        readonly property int guidePages: height > 0 && guideHeight > 0
          ? (guideHeight + minFirstPageContent > height
              ? Math.max(1, Math.ceil(guideHeight / height))
              : 0)
          : 0
        readonly property real firstPageInset: guidePages > 0 ? 0 : guideHeight
        onFirstPageInsetChanged: Qt.callLater(root.reflowColumns)
        onGuidePagesChanged: if (height > 0 && root.horizontal) Qt.callLater(root.reflowColumns)
        onWidthChanged: Qt.callLater(root.reflowColumns)
        onHeightChanged: Qt.callLater(root.reflowColumns)

        // Each column is as wide as its text. Sections start a new column,
        // a full column continues to the right, and the next page starts
        // only when the row of columns runs out of width.
        Item {
          id: flowBoard
          width: horizontalList.width
          height: Math.max(horizontalList.height, horizontalList.guideHeight,
            root.flowColumns.length ? (horizontalList.guidePages + root.pageCount) * horizontalList.height : 0)

          Repeater {
            model: root.flowFrames
            delegate: Rectangle {
              objectName: "shortcutGroup"
              required property var modelData
              x: modelData.x
              y: modelData.y
              width: modelData.width
              height: {
                var tallest = 0;
                var frames = root.flowFrames;
                for (var f = 0; f < frames.length; f++) {
                  if (frames[f].page !== modelData.page)
                    continue;
                  for (var i = frames[f].first; i <= frames[f].last; i++) {
                    var column = flowRepeater.itemAt(i);
                    if (column)
                      tallest = Math.max(tallest, column.height);
                  }
                }
                return tallest;
              }
              color: "transparent"
              radius: Math.min(Commons.Style.cornerRadius, root.sectionPadding)
              border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.24)
            }
          }

          Repeater {
            id: flowRepeater
            model: root.horizontal ? root.flowColumns : []
            delegate: Item {
              id: columnItem
              required property var modelData
              required property int index
              height: cells.height + 2 * root.sectionPadding
              // Measured in measureContent(). A binding here loops: the column
              // lays out the same children the width is read from.
              property real contentWidth: 1
              function measureContent() {
                var w = 1;
                var kids = cells.children;
                for (var n = 0; n < kids.length; n++) {
                  var child = kids[n];
                  if (!child || child.objectName !== "columnCell")
                    continue;
                  if (child.wantedWidth > w)
                    w = child.wantedWidth;
                }
                w = Math.ceil(w);
                if (contentWidth !== w)
                  contentWidth = w;
              }
              onContentWidthChanged: Qt.callLater(root.reflowColumns)
              Component.onCompleted: Qt.callLater(root.reflowColumns)

              Column {
                id: cells
                x: root.sectionPadding
                y: root.sectionPadding
                width: Math.max(0, columnItem.width - 2 * root.sectionPadding)
                spacing: root.packedRowSpacing

                Repeater {
                  model: columnItem.modelData.entries
                  delegate: Item {
                    id: cell
                    objectName: "columnCell"
                    required property var modelData
                    required property int index
                    // A subgroup's rows share a frame; the column's row spacing joins them.
                    readonly property var entries: columnItem.modelData.entries
                    readonly property string subgroup: cell.modelData.header ? "" : String(cell.modelData.subgroup || "")
                    readonly property bool lastInSubgroup: subgroup !== "" && (index + 1 >= entries.length ||
                      entries[index + 1].subheader === true || String(entries[index + 1].subgroup || "") !== subgroup)
                    readonly property real inset: subgroup !== "" ? Commons.Style.space(4) : 0
                    readonly property real topPad: cell.modelData.subheader === true ? Commons.Style.space(2) : 0
                    readonly property real bottomPad: lastInSubgroup ? Commons.Style.space(2) : 0
                    width: cells.width
                    height: topPad + bottomPad + (cell.modelData.header ? headerMeasure.implicitHeight
                      : cell.modelData.subheader ? subheaderText.implicitHeight : actionRow.implicitHeight)
                    readonly property real wantedWidth: 2 * inset + (cell.modelData.header ? headerMeasure.implicitWidth
                      : cell.modelData.subheader ? subheaderText.implicitWidth : actionRow.textWidth)

                    Item {
                      objectName: "subgroupFrame"
                      visible: cell.subgroup !== ""
                      width: parent.width
                      y: cell.modelData.subheader === true ? 0 : -root.packedRowSpacing
                      height: parent.height - y
                      clip: true

                      Rectangle {
                        width: parent.width
                        y: cell.modelData.subheader === true ? 0 : -1
                        height: parent.height - y + (cell.lastInSubgroup ? 0 : 1)
                        color: "transparent"
                        border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.18)
                      }
                    }
                    onWantedWidthChanged: Qt.callLater(columnItem.measureContent)
                    Component.onCompleted: Qt.callLater(columnItem.measureContent)

                    Text {
                      id: headerMeasure
                      visible: false
                      text: String(cell.modelData.title).toUpperCase()
                      textFormat: Text.PlainText
                      font.family: root.fontFamily
                      font.pixelSize: root.horizontalFontSize
                      font.bold: true
                      wrapMode: Text.NoWrap
                    }

                    Text {
                      visible: cell.modelData.header
                      width: parent.width
                      text: headerMeasure.text
                      textFormat: Text.PlainText
                      color: root.accent
                      font.family: root.fontFamily
                      font.pixelSize: root.horizontalFontSize
                      font.bold: true
                      font.underline: horizontalHeaderLinkMouse.containsMouse && String(cell.modelData.manualUrl || "") !== ""
                      wrapMode: headerMeasure.implicitWidth > parent.width ? Text.WordWrap : Text.NoWrap
                      elide: Text.ElideNone

                      MouseArea {
                        id: horizontalHeaderLinkMouse
                        anchors.fill: parent
                        enabled: parent.visible && String(cell.modelData.manualUrl || "") !== ""
                        hoverEnabled: enabled
                        cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                        onClicked: root.openManualUrl(String(cell.modelData.manualUrl || ""))
                      }

                      ToolTip {
                        visible: horizontalHeaderLinkMouse.containsMouse && String(cell.modelData.manualUrl || "") !== ""
                        delay: 350
                        text: String(cell.modelData.manualTopic || "") !== ""
                          ? "Omarchy manual: " + String(cell.modelData.manualTopic)
                          : "Open Omarchy manual"
                        padding: 0
                        background: Rectangle {
                          color: Commons.Color.tooltip ? Commons.Color.tooltip.background : Commons.Color.menu.background
                          border.color: Commons.Color.tooltip ? Commons.Color.tooltip.border : root.accent
                          border.width: 1
                          radius: 4
                        }
                        contentItem: Text {
                          text: String(cell.modelData.manualTopic || "") !== ""
                            ? "Omarchy manual: " + String(cell.modelData.manualTopic)
                            : "Open Omarchy manual"
                          textFormat: Text.PlainText
                          color: Commons.Color.tooltip ? Commons.Color.tooltip.text : root.foreground
                          font.family: root.fontFamily
                          font.pixelSize: root.horizontalFontSize
                          padding: 6
                        }
                      }
                    }

                    Text {
                      id: subheaderText
                      objectName: "subgroupLabel"
                      visible: cell.modelData.subheader === true
                      x: cell.inset
                      y: cell.topPad
                      width: parent.width - 2 * cell.inset
                      text: String(cell.modelData.title)
                      textFormat: Text.PlainText
                      color: root.foreground
                      opacity: 0.75
                      font.family: root.fontFamily
                      font.pixelSize: root.horizontalFontSize
                      font.bold: true
                      wrapMode: Text.NoWrap
                    }

                    ShortcutRow {
                      id: actionRow
                      pressedKeys: root.effectivePressedKeys
                      layoutFamily: root.effectiveLayoutFamily
                      pressedColor: root.partialPressedColor
                      chordPressedColor: root.chordAccent
                      visible: !cell.modelData.header && cell.modelData.subheader !== true
                      x: cell.inset
                      width: parent.width - 2 * cell.inset
                      sizeToText: true
                      keys: String(cell.modelData.keys)
                      action: String(cell.modelData.action)
                      manualUrl: String(cell.modelData.manualUrl || "")
                      manualTopic: String(cell.modelData.manualTopic || "")
                      foreground: root.foreground
                      linkHoverColor: root.accent
                      tooltipBackground: Commons.Color.tooltip ? Commons.Color.tooltip.background : Commons.Color.menu.background
                      tooltipForeground: Commons.Color.tooltip ? Commons.Color.tooltip.text : root.foreground
                      tooltipBorder: Commons.Color.tooltip ? Commons.Color.tooltip.border : root.accent
                      showKeyTooltips: root.keyHoverTooltips
                      onLinkActivated: function(url) { root.openManualUrl(url); }
                      fontFamily: root.fontFamily
                      keyFontFamily: Commons.Style.font.monoFamily || root.fontFamily
                      fontSize: root.horizontalFontSize
                      symbolSize: root.horizontalSymbolSize
                      returnSize: root.horizontalReturnSize
                      returnOffset: Commons.Style.space(2)
                      keyHorizontalPadding: Commons.Style.space(8)
                      keyVerticalPadding: Commons.Style.space(2)
                      actionGap: Commons.Style.space(5)
                    }
                  }
                }
              }
            }
          }
        }
      }

      PagingHint {
        id: moreAboveHint
        objectName: "moreAbove"
        above: true
        visible: root.pagingHintsVisible && root.scrollY > 1
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: Commons.Style.space(2)
      }

      Rectangle {
        id: herdrPaneHelpWrap
        anchors.left: parent.left
        anchors.bottom: parent.bottom
        anchors.margins: Commons.Style.space(2)
        visible: herdrPaneHelp.shouldShow
        width: Math.max(
          0,
          Math.min(
            parent.width - (moreBelowHint.visible ? moreBelowHint.width + Commons.Style.space(8) : Commons.Style.space(4)),
            herdrPaneHelp.implicitWidth + Commons.Style.space(10)
          )
        )
        height: herdrPaneHelp.implicitHeight + Commons.Style.space(6)
        radius: Commons.Style.cornerRadius
        color: Commons.Color.background
        border.width: 1
        border.color: Commons.Util.alpha(root.accent, 0.45)

        Text {
          id: herdrPaneHelp
          objectName: "herdrPaneHelp"
          anchors.centerIn: parent
          width: Math.min(parent.width - Commons.Style.space(10), implicitWidth)
          readonly property string helpUrl: root.cheatsheetManualUrl + "configure.html#herdr-tracking"
          readonly property var selection: root.shortcutService.snapshotIsCurrent()
            ? root.shortcutService.snapshot.data : null
          readonly property bool herdrTabSelected: {
            if (root.tab < 0 || root.tab >= root.layers.length)
              return false;
            for (var i = root.tab; i < root.layers.length; i++) {
              var layer = root.layers[i] || {};
              var app = layer.app || {};
              var key = String(app.key || layer.key || "").toLowerCase();
              if (key === "tui:herdr" || key === "app:herdr")
                return true;
            }
            return false;
          }
          readonly property bool shouldShow: !!selection && selection.paneSource === "server" &&
            !!selection.paneId && selection.multipleHerdrClients === true &&
            herdrTabSelected
          text: "Seeing the wrong app from herdr?"
          textFormat: Text.PlainText
          color: herdrHelpMouse.containsMouse ? root.accent : root.foreground
          opacity: herdrHelpMouse.containsMouse ? 1.0 : 0.85
          font.family: root.fontFamily
          font.pixelSize: Commons.Style.font.caption
          font.underline: true
          elide: Text.ElideRight

          MouseArea {
            id: herdrHelpMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.openManualUrl(herdrPaneHelp.helpUrl)
          }
        }
      }

      PagingHint {
        id: moreBelowHint
        objectName: "moreBelow"
        above: false
        visible: {
          var view = root.horizontal ? horizontalList : list;
          var herdrReserve = herdrPaneHelpWrap.visible
            ? herdrPaneHelpWrap.height + Commons.Style.space(4) : 0;
          var baseHeight = root.horizontal
            ? viewportArea.height - viewportArea.horizontalBottomBarHeight
            : viewportArea.height - viewportArea.verticalTopBarHeight - herdrReserve;
          return root.pagingHintsVisible && baseHeight > 0
            && view.contentHeight > baseHeight + 1 && !view.atYEnd;
        }
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: Commons.Style.space(2)
      }

      Text {
        anchors.centerIn: horizontalList
        width: parent.width - Commons.Style.space(12)
        visible: root.horizontal && root.sections.length === 0
        text: root.loading || root.status === "pending" ? "…" : (root.tab === 0 && !root.app ? "Focus a window" : "Nothing to show")
        textFormat: Text.PlainText
        color: root.foreground
        opacity: 0.45
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        font.family: root.fontFamily
        font.pixelSize: Commons.Style.font.caption
      }
    }
  }
}
