import Quickshell
import Quickshell.Hyprland
import Quickshell.Io
import Quickshell.Wayland
import QtQuick
import qs.Commons as Commons
import qs.Ui
import "ui"
import "lib/WindowChrome.js" as WindowChrome

// Standalone shortcut panel, docked along a screen edge.
//
// The layer-shell exclusive zone lets Hyprland tile windows around the panel.
//
// Toggled from a keybinding:
//   omarchy-shell shell toggle ntw.cheatsheet '{}'
Item {
  id: root

  // Injected by the Omarchy plugin host.
  property var shell: null
  property var manifest: null

  RuntimeBindings {
    enabled: root.manifest !== null && root.manifest.keepLoaded === true
  }

  property bool opened: false
  property string edge: "bottom"
  property bool explicitEdgeSet: false
  readonly property var dockEdges: ["right", "top", "left", "bottom"]
  property string pinnedMonitor: ""
  property bool followFocusedMonitor: false
  property bool showOnAllMonitors: false
  property var edgesByMonitor: ({})
  readonly property bool cycleMonitorEnabled: !root.followFocusedMonitor && !root.showOnAllMonitors
  readonly property string activeEdge: root.showOnAllMonitors ? root.edgeForMonitor(root.focusedMonitorName()) : root.edge
  readonly property bool horizontal: activeEdge === "top" || activeEdge === "bottom"
  property real heightFraction: 0.25
  property int heightOverride: 0
  readonly property int minHeight: Commons.Style.space(180)
  readonly property int defaultMinHeight: Commons.Style.space(220)
  readonly property int maxHeight: Commons.Style.space(640)
  readonly property int heightStep: Commons.Style.space(40)
  // Fraction of the screen the rail takes, clamped to something readable.
  property real widthFraction: 0.13
  property int widthOverride: 0
  readonly property int minWidth: Commons.Style.space(210)
  readonly property int defaultMinWidth: Commons.Style.space(240)
  readonly property int defaultMaxWidth: Commons.Style.space(420)
  readonly property int maxWidth: Commons.Style.space(640)
  readonly property int widthStep: Commons.Style.space(40)
  readonly property string prefsDir: (Quickshell.env("XDG_STATE_HOME") || Quickshell.env("HOME") + "/.local/state") + "/omarchy"
  readonly property string prefsPath: prefsDir + "/cheatsheet-prefs.json"
  property bool keepSelectedTab: true
  property bool highlightPressedKeys: true
  property bool hideXf86Keys: false
  property bool transparent: false
  property bool keyHoverTooltips: false
  property bool monitorRemapping: false
  property string lastMappedScreenName: ""
  property bool configureOpen: false
  property string pendingPrefsText: ""
  property bool prefsDirRetried: false

  function activeDock() {
    return root.activeEdge === "top" ? topDock
      : root.activeEdge === "left" ? leftDock
      : root.activeEdge === "bottom" ? bottomDock : rightDock;
  }

  function edgeForMonitor(name) {
    return WindowChrome.edgeForMonitor(root.edgesByMonitor, name, root.edge);
  }

  function mirrorScreens() {
    if (!root.showOnAllMonitors)
      return [];
    var activeName = root.activeMonitorName();
    var all = root.connectedScreens();
    var out = [];
    for (let i = 0; i < all.length; i++) {
      if (String(all[i].name) !== activeName)
        out.push(all[i]);
    }
    return out;
  }

  function activeScreenWidth() {
    var dock = activeDock();
    return dock && dock.screen && dock.screen.width > 0 ? dock.screen.width : 1920;
  }

  function activeScreenHeight() {
    var dock = activeDock();
    return dock && dock.screen && dock.screen.height > 0 ? dock.screen.height : 1080;
  }

  function resolvedWidth(screenWidth) {
    return WindowChrome.resolveWidth(screenWidth, {
      fraction: root.widthFraction,
      override: root.widthOverride,
      min: root.minWidth,
      defaultMin: root.defaultMinWidth,
      max: root.maxWidth,
      defaultMax: root.defaultMaxWidth
    });
  }

  function resolvedHeight(screenHeight) {
    return WindowChrome.resolveHeight(screenHeight, {
      fraction: root.heightFraction,
      override: root.heightOverride,
      min: root.minHeight,
      max: root.maxHeight,
      defaultMin: root.defaultMinHeight
    });
  }

  function connectedScreens() {
    var out = [];
    var all = Quickshell.screens || [];
    for (let i = 0; i < all.length; i++) {
      const s = all[i];
      if (s && s.name && s.name !== "FALLBACK" && s.width > 0 && s.height > 0)
        out.push(s);
    }
    return out;
  }

  function findScreenByName(name) {
    if (!name)
      return null;
    var screens = connectedScreens();
    for (let i = 0; i < screens.length; i++) {
      if (screens[i].name === name)
        return screens[i];
    }
    return null;
  }

  function focusedMonitorName() {
    return Hyprland.focusedMonitor && Hyprland.focusedMonitor.name
      ? String(Hyprland.focusedMonitor.name)
      : "";
  }

  readonly property var targetScreen: {
    if (root.followFocusedMonitor || root.showOnAllMonitors)
      return root.findScreenByName(root.focusedMonitorName());
    if (root.pinnedMonitor !== "") {
      const pinned = root.findScreenByName(root.pinnedMonitor);
      if (pinned)
        return pinned;
      return root.findScreenByName(root.focusedMonitorName());
    }
    return null;
  }

  function activeMonitorName() {
    var dock = activeDock();
    if (dock && dock.screen && dock.screen.name && dock.screen.name !== "FALLBACK")
      return String(dock.screen.name);
    if (root.targetScreen && root.targetScreen.name)
      return String(root.targetScreen.name);
    if (root.pinnedMonitor !== "")
      return root.pinnedMonitor;
    return root.focusedMonitorName();
  }

  function triggerMonitorRemap() {
    if (!root.opened)
      return;
    root.monitorRemapping = true;
    monitorRemapTimer.restart();
  }

  onTargetScreenChanged: {
    const nextName = root.targetScreen && root.targetScreen.name ? String(root.targetScreen.name) : "";
    if (!root.opened) {
      root.lastMappedScreenName = nextName;
      return;
    }
    if (nextName !== "" && nextName !== root.lastMappedScreenName) {
      root.lastMappedScreenName = nextName;
      root.triggerMonitorRemap();
    }
  }

  function savePrefs() {
    var serialized = WindowChrome.serializePrefs(
      root.widthOverride,
      root.heightOverride,
      root.keepSelectedTab,
      root.hideXf86Keys,
      root.transparent,
      root.edge,
      root.keyHoverTooltips,
      root.pinnedMonitor,
      root.followFocusedMonitor,
      root.showOnAllMonitors,
      root.edgesByMonitor
    );
    root.pendingPrefsText = serialized;
    root.prefsDirRetried = false;
    prefsFile.setText(serialized);
  }
  // Hyprland's general:gaps_out, so the card lines up with the windows.
  // Commons.Style.gapsOut is only half of it.
  property var windowGaps: ({
      top: 10,
      right: 10,
      bottom: 10,
      left: 10
    })
  // Hyprland general:border_size. Zero hides the card line, same as a window.
  property int windowBorder: 2

  function refreshWindowChrome() {
    windowGapsProc.running = false;
    windowBorderProc.running = false;
    windowGapsProc.running = true;
    windowBorderProc.running = true;
  }

  function applyOpenGeometry(payload) {
    if (dockEdges.indexOf(payload.edge) >= 0) {
      root.edge = payload.edge;
      root.explicitEdgeSet = true;
    }
    var fraction = Number(payload.widthFraction);
    if (isFinite(fraction) && fraction > 0.02 && fraction < 0.5) {
      root.widthFraction = fraction;
      root.widthOverride = 0;
    }
    var explicitWidth = Number(payload.width);
    if (isFinite(explicitWidth) && explicitWidth > 0)
      root.widthOverride = WindowChrome.stepWidth(explicitWidth, 0, root.minWidth, root.maxWidth, root.activeScreenWidth());
    var height = Number(payload.heightFraction);
    if (isFinite(height) && height >= 0.15 && height <= 0.5) {
      root.heightFraction = height;
      root.heightOverride = 0;
    }
    var explicitHeight = Number(payload.height);
    if (isFinite(explicitHeight) && explicitHeight > 0)
      root.heightOverride = WindowChrome.stepHeight(explicitHeight, 0, root.minHeight, root.maxHeight, root.activeScreenHeight());
  }

  function applyOpenPrefs(payload) {
    var prefsChanged = false;
    if (typeof payload.keepSelectedTab === "boolean") {
      root.keepSelectedTab = payload.keepSelectedTab;
      prefsChanged = true;
    }
    if (typeof payload.hideXf86Keys === "boolean") {
      root.hideXf86Keys = payload.hideXf86Keys;
      prefsChanged = true;
    }
    if (typeof payload.monitor === "string") {
      root.pinnedMonitor = payload.monitor.trim();
      prefsChanged = true;
    }
    if (typeof payload.followFocusedMonitor === "boolean") {
      root.followFocusedMonitor = payload.followFocusedMonitor;
      prefsChanged = true;
    }
    return prefsChanged;
  }

  function open(payloadJson) {
    var payload = WindowChrome.parsePayload(payloadJson);
    applyOpenGeometry(payload);
    if (applyOpenPrefs(payload))
      root.savePrefs();
    root.opened = true;
  }

  function close() {
    root.opened = false;
  }

  readonly property string keyboardFocusMode: sheet.searching ? "exclusive" : "none"

  // omarchy-shell shell call ntw.cheatsheet toggleSearch '{}' opens the sheet
  // too, so the search binding works while the sheet is closed.
  function toggleSearch() {
    if (root.configureOpen)
      root.configureOpen = false;
    if (!root.opened)
      root.open("{}");
    sheet.toggleSearch();
  }

  function closeSearch() {
    sheet.closeSearch();
  }

  function toggle() {
    if (root.opened)
      root.dismiss();
    else
      root.open("{}");
  }

  // Reachable as: omarchy-shell shell call ntw.cheatsheet switchTab '{}'
  // The shell only routes this while the panel is loaded, which is exactly
  // when switching tabs means anything.
  function switchTab() {
    sheet.switchTab();
  }

  function previousTab() {
    sheet.previousTab();
  }

  function pageUp() {
    sheet.pageUp();
  }
  function pageDown() {
    sheet.pageDown();
  }
  function cycleEdge() {
    if (root.showOnAllMonitors) {
      const mon = root.focusedMonitorName() || root.activeMonitorName();
      if (mon !== "") {
        const cur = root.edgeForMonitor(mon);
        const next = dockEdges[(dockEdges.indexOf(cur) + 1) % dockEdges.length];
        const copy = Object.assign({}, root.edgesByMonitor || {});
        copy[mon] = next;
        root.edgesByMonitor = copy;
        root.savePrefs();
        return;
      }
    }
    root.edge = dockEdges[(dockEdges.indexOf(root.edge) + 1) % dockEdges.length];
    root.explicitEdgeSet = true;
    root.savePrefs();
  }

  function cycleMonitor() {
    if (!root.cycleMonitorEnabled)
      return;
    var screens = root.connectedScreens();
    var names = [];
    for (let i = 0; i < screens.length; i++)
      names.push(String(screens[i].name));
    var current = root.activeMonitorName();
    var next = WindowChrome.nextScreenName(names, current);
    var changed = next !== "" && next !== root.pinnedMonitor;
    if (next !== "")
      root.pinnedMonitor = next;
    if (changed) {
      root.savePrefs();
      if (root.opened && names.length > 1)
        root.triggerMonitorRemap();
    }
  }

  function toggleFollowFocusedMonitor() {
    root.followFocusedMonitor = !root.followFocusedMonitor;
    if (root.followFocusedMonitor) {
      root.showOnAllMonitors = false;
    } else {
      const current = root.activeMonitorName();
      if (current !== "")
        root.pinnedMonitor = current;
    }
    root.savePrefs();
  }

  function toggleShowOnAllMonitors() {
    root.showOnAllMonitors = !root.showOnAllMonitors;
    if (root.showOnAllMonitors) {
      root.followFocusedMonitor = false;
    } else {
      const current = root.activeMonitorName();
      if (current !== "")
        root.pinnedMonitor = current;
    }
    root.savePrefs();
  }

  function resetSizeAxis(axis) {
    if (axis === "all") {
      root.widthOverride = 0;
      root.heightOverride = 0;
    } else if (axis === "width" || (axis !== "height" && !root.horizontal)) {
      root.widthOverride = 0;
    } else {
      root.heightOverride = 0;
    }
    root.savePrefs();
  }

  function stepAxis(axis, delta) {
    var useHeight = axis === "height" || (axis !== "width" && root.horizontal);
    if (useHeight) {
      const screenHeight = root.activeScreenHeight();
      root.heightOverride = WindowChrome.stepHeight(root.resolvedHeight(screenHeight), delta, root.minHeight, root.maxHeight, screenHeight);
    } else {
      const screenWidth = root.activeScreenWidth();
      root.widthOverride = WindowChrome.stepWidth(root.resolvedWidth(screenWidth), delta, root.minWidth, root.maxWidth, screenWidth);
    }
    root.savePrefs();
  }

  function stepActiveAxis(delta) {
    root.stepAxis("", delta);
  }

  function widen(payloadJson) {
    var payload = WindowChrome.parsePayload(payloadJson);
    var step = WindowChrome.parseStep(payload, root.horizontal ? root.heightStep : root.widthStep);
    root.stepActiveAxis(step);
  }

  function narrow(payloadJson) {
    var payload = WindowChrome.parsePayload(payloadJson);
    var step = WindowChrome.parseStep(payload, root.horizontal ? root.heightStep : root.widthStep);
    root.stepActiveAxis(-step);
  }

  function resetSize() {
    root.resetSizeAxis("");
  }

  function adjustSize(payloadJson) {
    var payload = WindowChrome.parsePayload(payloadJson);
    if (payload.reset === true) {
      root.resetSizeAxis(payload.axis);
      return;
    }
    var changed = false;
    var explicitWidth = Number(payload.width);
    if (isFinite(explicitWidth) && explicitWidth > 0) {
      root.widthOverride = WindowChrome.stepWidth(explicitWidth, 0, root.minWidth, root.maxWidth, root.activeScreenWidth());
      changed = true;
    }
    var explicitHeight = Number(payload.height);
    if (isFinite(explicitHeight) && explicitHeight > 0) {
      root.heightOverride = WindowChrome.stepHeight(explicitHeight, 0, root.minHeight, root.maxHeight, root.activeScreenHeight());
      changed = true;
    }
    if (changed) {
      root.savePrefs();
      return;
    }
    var delta = Number(payload.delta);
    if (!isFinite(delta))
      delta = Number(payload.step);
    if (isFinite(delta) && delta !== 0)
      root.stepAxis(payload.axis, delta);
  }

  function adjustWidth(payloadJson) {
    var payload = WindowChrome.parsePayload(payloadJson);
    if (payload.reset === true) {
      root.resetSizeAxis("width");
      return;
    }
    var explicitWidth = Number(payload.width);
    if (isFinite(explicitWidth) && explicitWidth > 0) {
      root.widthOverride = WindowChrome.stepWidth(explicitWidth, 0, root.minWidth, root.maxWidth, root.activeScreenWidth());
      root.savePrefs();
      return;
    }
    var delta = Number(payload.delta);
    if (!isFinite(delta))
      delta = Number(payload.step);
    if (isFinite(delta) && delta !== 0)
      root.stepAxis("width", delta);
  }

  function toggleAllChords() {
    sheet.toggleAllChords();
  }

  function toggleGrouping() {
    sheet.toggleGrouping();
  }

  function toggleKeyHighlights() {
    root.highlightPressedKeys = !root.highlightPressedKeys;
  }

  function togglePagingHints() {
    sheet.togglePagingHints();
  }

  function toggleHelp() {
    sheet.toggleHelp();
  }

  function toggleKeyReference() {
    sheet.toggleKeyReference();
  }

  function toggleKeepTab() {
    root.keepSelectedTab = !root.keepSelectedTab;
    root.savePrefs();
  }

  function toggleTransparency() {
    root.transparent = !root.transparent;
    root.savePrefs();
  }

  function toggleHideXf86() {
    root.hideXf86Keys = !root.hideXf86Keys;
    root.savePrefs();
  }

  function toggleKeyHoverTooltips() {
    root.keyHoverTooltips = !root.keyHoverTooltips;
    root.savePrefs();
  }

  function updateAppKeys() {
    if (sheet.searching)
      sheet.closeSearch();
    sheet.updateAppKeysWithAgent();
  }

  function customizeWithAgent() {
    if (sheet.searching)
      sheet.closeSearch();
    sheet.customizeWithAgent();
  }

  function openManual() {
    if (sheet.searching)
      sheet.closeSearch();
    sheet.openCheatsheetManual();
  }

  function configure(payloadJson) {
    var payload = WindowChrome.parsePayload(payloadJson);
    var nextOpen = typeof payload.open === "boolean" ? payload.open : !root.configureOpen;
    if (nextOpen && sheet.searching)
      sheet.closeSearch();
    root.configureOpen = nextOpen;
  }

  // Read-only diagnostics for shell IPC and live verification.
  function status() {
    var screenWidth = root.activeScreenWidth();
    var screenHeight = root.activeScreenHeight();
    return JSON.stringify({
      version: root.manifest ? String(root.manifest.version || "") : "",
      opened: root.opened,
      edge: root.activeEdge,
      width: root.resolvedWidth(screenWidth),
      widthOverride: root.widthOverride > 0 ? root.widthOverride : null,
      minWidth: root.minWidth,
      maxWidth: WindowChrome.effectiveMaxWidth(screenWidth, root.minWidth, root.maxWidth),
      height: root.resolvedHeight(screenHeight),
      heightOverride: root.heightOverride > 0 ? root.heightOverride : null,
      minHeight: root.minHeight,
      maxHeight: WindowChrome.effectiveMaxHeight(screenHeight, root.minHeight, root.maxHeight),
      tab: sheet.tab,
      tabName: sheet.currentTabName,
      rowCount: sheet.rows.length,
      highlightPressedKeys: root.highlightPressedKeys,
      helpVisible: sheet.helpVisible,
      keyReferenceVisible: sheet.keyReferenceVisible,
      keepSelectedTab: root.keepSelectedTab,
      hideXf86Keys: root.hideXf86Keys,
      transparent: root.transparent,
      keyHoverTooltips: root.keyHoverTooltips,
      monitor: root.activeMonitorName(),
      pinnedMonitor: root.pinnedMonitor,
      followFocusedMonitor: root.followFocusedMonitor,
      showOnAllMonitors: root.showOnAllMonitors,
      cycleMonitorEnabled: root.cycleMonitorEnabled,
      edgesByMonitor: root.edgesByMonitor,
      monitorCount: root.connectedScreens().length,
      configureOpen: root.configureOpen,
      searching: sheet.searching,
      keyboardFocus: root.keyboardFocusMode,
      pagingHintsVisible: sheet.pagingHintsVisible,
      windowBorder: root.windowBorder,
      windowGaps: root.windowGaps,
      scrollY: sheet.scrollY,
      loading: sheet.loading,
      status: sheet.status,
      error: sheet.errorText,
      clients: sheet.shortcutService.clients.length
    });
  }

  function dismiss() {
    root.close();
    if (root.shell && typeof root.shell.hide === "function")
      root.shell.hide((root.manifest && root.manifest.id) || "ntw.cheatsheet");
  }

  // A mapped layer surface keeps its old buffer until the compositor configures
  // its new size. Fixed anchors keep that buffer on its original edge.
  component DockSurface: PanelWindow {
    id: panel
    required property string dockEdge
    readonly property bool wide: dockEdge === "top" || dockEdge === "bottom"
    readonly property alias contentHost: inset
    screen: root.targetScreen
    visible: root.opened && !root.monitorRemapping && root.activeEdge === dockEdge
    function captureInitialMonitor() {
      if (!panel.visible)
        return;
      if (panel.screen && panel.screen.name && panel.screen.name !== "FALLBACK") {
        root.lastMappedScreenName = String(panel.screen.name);
        if (!root.followFocusedMonitor && root.pinnedMonitor === "") {
          root.pinnedMonitor = String(panel.screen.name);
          root.savePrefs();
        }
      }
    }
    onVisibleChanged: captureInitialMonitor()
    onScreenChanged: captureInitialMonitor()
    // Each dock anchors to three edges and reserves space on its dock edge.
    anchors {
      top: panel.dockEdge !== "bottom"
      bottom: panel.dockEdge !== "top"
      left: panel.dockEdge !== "right"
      right: panel.dockEdge !== "left"
    }
    implicitHeight: panel.wide ? root.resolvedHeight(screen ? screen.height : 1080) : 0
    implicitWidth: root.resolvedWidth(screen ? screen.width : 1920)
    color: "transparent"
    WlrLayershell.namespace: "ntw-cheatsheet"
    WlrLayershell.layer: WlrLayer.Top
    // Take the keyboard only while searching: the rail exists to describe the
    // window you are already typing in. Every way search ends drops it again.
    WlrLayershell.keyboardFocus: root.keyboardFocusMode === "exclusive" ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    // Reserve the strip rather than float over it.
    exclusionMode: ExclusionMode.Auto

    BorderSurface {
      id: card
      anchors.fill: parent
      // Windows keep their own gap on the side facing a vertical rail.
      anchors.topMargin: root.windowGaps.top
      anchors.rightMargin: panel.dockEdge === "left" ? 0 : root.windowGaps.right
      anchors.bottomMargin: root.windowGaps.bottom
      anchors.leftMargin: panel.dockEdge === "right" ? 0 : root.windowGaps.left
      radius: Commons.Style.cornerRadius
      color: Commons.Util.alpha(Commons.Color.background, root.transparent ? 0.78 : 1.0)
      borderSpec: Commons.Border.withWidth(Commons.Border.surfaceSpec("popups", "border", Commons.Color.popups.border, root.windowBorder), root.windowBorder)
      padding: Commons.Style.spacing.panelPadding

      // BorderSurface's padding only computes the insets — it does not inset
      // children — so the content has to take them as margins itself, or it
      // sits flush against the border.
      Item {
        id: inset
        anchors.fill: parent
        anchors.leftMargin: card.contentLeftInset
        anchors.rightMargin: card.contentRightInset
        anchors.topMargin: card.contentTopInset
        anchors.bottomMargin: card.contentBottomInset
      }
    }
  }

  // Click-outside catcher while searching: sits beneath the docked cheatsheet
  // without taking keyboard focus or reserving screen space.
  PanelWindow {
    id: searchDismissBackdrop
    screen: root.targetScreen
    visible: root.opened && !root.monitorRemapping && sheet.searching
    anchors {
      top: true
      bottom: true
      left: true
      right: true
    }
    color: "transparent"
    WlrLayershell.namespace: "ntw-cheatsheet-backdrop"
    WlrLayershell.layer: WlrLayer.Top
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
    exclusionMode: ExclusionMode.Ignore

    MouseArea {
      anchors.fill: parent
      onClicked: sheet.closeSearch()
    }
  }

  DockSurface { id: rightDock; dockEdge: "right" }
  DockSurface { id: topDock; dockEdge: "top" }
  DockSurface { id: leftDock; dockEdge: "left" }
  DockSurface { id: bottomDock; dockEdge: "bottom" }

  CheatSheet {
    id: sheet
    parent: root.activeEdge === "top" ? topDock.contentHost
      : root.activeEdge === "left" ? leftDock.contentHost
      : root.activeEdge === "bottom" ? bottomDock.contentHost : rightDock.contentHost
    anchors.fill: parent
    active: root.opened
    sessionLocked: Boolean(root.shell && root.shell.sessionLocked)
    ownHeldKeys: true
    hostControlsHighlight: true
    highlightPressedKeys: root.highlightPressedKeys
    onToggleKeyHighlightsRequested: root.toggleKeyHighlights()
    horizontal: root.horizontal
    dockEdge: root.activeEdge
    cycleMonitorEnabled: root.cycleMonitorEnabled
    keepSelectedTab: root.keepSelectedTab
    hideXf86Keys: root.hideXf86Keys
    transparent: root.transparent
    keyHoverTooltips: root.keyHoverTooltips
    onToggleKeepTabRequested: root.toggleKeepTab()
    onToggleTransparencyRequested: root.toggleTransparency()
    onCloseRequested: root.dismiss()
    onCycleEdgeRequested: root.cycleEdge()
    onCycleMonitorRequested: root.cycleMonitor()
    onWidenRequested: root.widen("{}")
    onNarrowRequested: root.narrow("{}")
    onResetSizeRequested: root.resetSize()
    onConfigureRequested: root.configure()
  }

  // Additional docked panels for non-focused monitors when Display on All Monitors is enabled.
  Variants {
    model: root.opened && root.showOnAllMonitors ? root.mirrorScreens() : []
    delegate: PanelWindow {
      id: mirrorPanel
      required property var modelData
      readonly property string mirrorEdge: root.edgeForMonitor(modelData ? String(modelData.name || "") : "")
      readonly property bool wide: mirrorEdge === "top" || mirrorEdge === "bottom"
      screen: modelData
      visible: root.opened && root.showOnAllMonitors && !root.monitorRemapping
      anchors {
        top: mirrorEdge === "top" || !wide
        bottom: mirrorEdge === "bottom" || !wide
        left: mirrorEdge === "left" || wide
        right: mirrorEdge === "right" || wide
      }
      implicitWidth: wide ? 0 : root.resolvedWidth(screen && screen.width > 0 ? screen.width : 1920)
      implicitHeight: wide ? root.resolvedHeight(screen && screen.height > 0 ? screen.height : 1080) : 0
      color: "transparent"
      WlrLayershell.namespace: "ntw-cheatsheet-mirror"
      WlrLayershell.layer: WlrLayer.Top
      WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
      exclusionMode: ExclusionMode.Auto

      BorderSurface {
        id: mirrorCard
        anchors.fill: parent
        anchors.topMargin: root.windowGaps.top
        anchors.rightMargin: mirrorPanel.mirrorEdge === "left" ? 0 : root.windowGaps.right
        anchors.bottomMargin: root.windowGaps.bottom
        anchors.leftMargin: mirrorPanel.mirrorEdge === "right" ? 0 : root.windowGaps.left
        radius: Commons.Style.cornerRadius
        color: Commons.Util.alpha(Commons.Color.background, root.transparent ? 0.78 : 1.0)
        borderSpec: Commons.Border.withWidth(Commons.Border.surfaceSpec("popups", "border", Commons.Color.popups.border, root.windowBorder), root.windowBorder)
        padding: Commons.Style.spacing.panelPadding

        Item {
          anchors.fill: parent
          anchors.leftMargin: mirrorCard.contentLeftInset
          anchors.rightMargin: mirrorCard.contentRightInset
          anchors.topMargin: mirrorCard.contentTopInset
          anchors.bottomMargin: mirrorCard.contentBottomInset

          CheatSheet {
            anchors.fill: parent
            active: mirrorPanel.visible
            sessionLocked: Boolean(root.shell && root.shell.sessionLocked)
            ownHeldKeys: false
            hostControlsHighlight: true
            externalPressedKeys: sheet.effectivePressedKeys
            externalLayoutFamily: sheet.effectiveLayoutFamily
            highlightPressedKeys: root.highlightPressedKeys
            onToggleKeyHighlightsRequested: root.toggleKeyHighlights()
            horizontal: mirrorPanel.wide
            dockEdge: mirrorPanel.mirrorEdge
            cycleMonitorEnabled: false
            keepSelectedTab: root.keepSelectedTab
            hideXf86Keys: root.hideXf86Keys
            transparent: root.transparent
            keyHoverTooltips: root.keyHoverTooltips
            onToggleKeepTabRequested: root.toggleKeepTab()
            onToggleTransparencyRequested: root.toggleTransparency()
            onCloseRequested: root.dismiss()
            onCycleEdgeRequested: root.cycleEdge()
            onWidenRequested: root.widen("{}")
            onNarrowRequested: root.narrow("{}")
            onResetSizeRequested: root.resetSize()
            onConfigureRequested: root.configure()
          }
        }
      }
    }
  }

  ConfigureMenu {
    id: configureMenu
    objectName: "configureMenu"
    open: root.configureOpen
    setupScript: decodeURIComponent(String(Qt.resolvedUrl("scripts/cheatsheet-setup.py")).replace(/^file:\/\//, ""))
    keepSelectedTab: root.keepSelectedTab
    hideXf86Keys: root.hideXf86Keys
    keyHoverTooltips: root.keyHoverTooltips
    followFocusedMonitor: root.followFocusedMonitor
    showOnAllMonitors: root.showOnAllMonitors
    activeMonitorName: root.activeMonitorName()
    monitorCount: root.connectedScreens().length
    onCloseRequested: root.configureOpen = false
    onToggleKeepTabRequested: root.toggleKeepTab()
    onToggleHideXf86Requested: root.toggleHideXf86()
    onToggleKeyHoverTooltipsRequested: root.toggleKeyHoverTooltips()
    onToggleFollowFocusedMonitorRequested: root.toggleFollowFocusedMonitor()
    onToggleShowOnAllMonitorsRequested: root.toggleShowOnAllMonitors()
    onOpenManualRequested: root.openManual()
  }

  // general:gaps_out as CSS-style "top right bottom left", and
  // general:border_size for the card line. Re-read when the gaps toggle
  // file changes. Hyprland applies that file a moment later, so wait the
  // same 200ms the shell's Style uses before asking hyprctl.
  Process {
    id: windowGapsProc
    command: ["hyprctl", "-j", "getoption", "general:gaps_out"]
    running: true
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var gaps = WindowChrome.parseGaps(text);
        if (gaps)
          root.windowGaps = gaps;
      }
    }
  }

  Process {
    id: windowBorderProc
    command: ["hyprctl", "-j", "getoption", "general:border_size"]
    running: true
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var border = WindowChrome.parseBorder(text);
        if (border !== null)
          root.windowBorder = border;
      }
    }
  }

  Timer {
    id: chromeTimer
    interval: 200
    repeat: false
    onTriggered: root.refreshWindowChrome()
  }

  Timer {
    id: monitorRemapTimer
    interval: 16
    repeat: false
    onTriggered: root.monitorRemapping = false
  }

  FileView {
    id: prefsFile
    path: root.prefsPath
    watchChanges: true
    blockLoading: true
    atomicWrites: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: {
      var prefs = WindowChrome.parsePrefs(text());
      root.widthOverride = prefs.railWidth;
      root.heightOverride = prefs.horizontalHeight;
      root.keepSelectedTab = prefs.keepSelectedTab;
      root.hideXf86Keys = prefs.hideXf86Keys;
      root.transparent = prefs.transparent;
      root.keyHoverTooltips = prefs.keyHoverTooltips;
      root.pinnedMonitor = prefs.monitor;
      root.followFocusedMonitor = prefs.followFocusedMonitor;
      root.showOnAllMonitors = prefs.showOnAllMonitors;
      root.edgesByMonitor = prefs.edgesByMonitor;
      if (prefs.edge !== "" && !root.explicitEdgeSet)
        root.edge = prefs.edge;
    }
    onSaved: root.pendingPrefsText = ""
    onSaveFailed: {
      if (root.pendingPrefsText !== "" && !root.prefsDirRetried && !prefsDirProc.running) {
        root.prefsDirRetried = true;
        prefsDirProc.running = true;
      } else if (!prefsDirProc.running) {
        root.pendingPrefsText = "";
      }
    }
  }

  Process {
    id: prefsDirProc
    command: ["mkdir", "-p", root.prefsDir]
    running: false
    onExited: (code) => {
      if (code === 0 && root.pendingPrefsText !== "")
        prefsFile.setText(root.pendingPrefsText);
      else
        root.pendingPrefsText = "";
    }
  }

  FileView {
    path: root.prefsDir + "/toggles/hypr/window-no-gaps.lua"
    watchChanges: true
    printErrors: false
    onFileChanged: chromeTimer.restart()
  }

  Connections {
    target: Commons.Style
    function onGapsOutChanged() {
      root.refreshWindowChrome();
    }
    function onCornerRadiusChanged() {
      root.refreshWindowChrome();
    }
  }
}
