import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import QtQuick
import qs.Commons as Commons
import qs.Ui
import "WindowChrome.js" as WindowChrome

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

  property bool opened: false
  property string edge: "right"
  readonly property var dockEdges: ["right", "top", "left", "bottom"]
  readonly property bool horizontal: edge === "top" || edge === "bottom"
  property real heightFraction: 0.25
  // Fraction of the screen the rail takes, clamped to something readable.
  property real widthFraction: 0.10
  readonly property int minWidth: Commons.Style.space(210)
  readonly property int maxWidth: Commons.Style.space(420)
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

  function open(payloadJson) {
    var payload = ({});
    try {
      payload = JSON.parse(payloadJson || "{}") || ({});
    } catch (e) {
      payload = ({});
    }
    var fraction = Number(payload.widthFraction);
    if (isFinite(fraction) && fraction > 0.02 && fraction < 0.5)
      root.widthFraction = fraction;
    if (dockEdges.indexOf(payload.edge) >= 0)
      root.edge = payload.edge;
    var height = Number(payload.heightFraction);
    if (isFinite(height) && height >= 0.15 && height <= 0.5)
      root.heightFraction = height;
    root.opened = true;
  }

  function close() {
    root.opened = false;
  }

  readonly property string keyboardFocusMode: sheet.searching ? "exclusive" : "none"

  // omarchy-shell shell call ntw.cheatsheet toggleSearch '{}' opens the sheet
  // too, so the search binding works while the sheet is closed.
  function toggleSearch() {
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
    root.edge = dockEdges[(dockEdges.indexOf(root.edge) + 1) % dockEdges.length];
  }

  function toggleAllChords() {
    sheet.toggleAllChords();
  }

  function toggleGrouping() {
    sheet.toggleGrouping();
  }

  function toggleKeyHighlights() {
    sheet.toggleKeyHighlights();
  }

  function togglePagingHints() {
    sheet.togglePagingHints();
  }

  function toggleHelp() {
    sheet.toggleHelp();
  }

  // Read-only diagnostics for shell IPC and live verification.
  function status() {
    return JSON.stringify({
      version: root.manifest ? String(root.manifest.version || "") : "",
      opened: root.opened,
      edge: root.edge,
      tab: sheet.tab,
      tabName: sheet.currentTabName,
      rowCount: sheet.rows.length,
      highlightPressedKeys: sheet.highlightPressedKeys,
      helpVisible: sheet.helpVisible,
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
    visible: root.opened && root.edge === dockEdge
    // Each dock anchors to three edges and reserves space on its dock edge.
    anchors {
      top: panel.dockEdge !== "bottom"
      bottom: panel.dockEdge !== "top"
      left: panel.dockEdge !== "right"
      right: panel.dockEdge !== "left"
    }
    implicitHeight: panel.wide ? Math.round(Math.max(Commons.Style.space(220), (screen ? screen.height : 1080) * root.heightFraction)) : 0
    implicitWidth: Math.round(Math.max(root.minWidth, Math.min(root.maxWidth, (screen ? screen.width : 1920) * root.widthFraction)))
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
      color: Commons.Util.alpha(Commons.Color.background, 1.0)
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

  DockSurface { id: rightDock; dockEdge: "right" }
  DockSurface { id: topDock; dockEdge: "top" }
  DockSurface { id: leftDock; dockEdge: "left" }
  DockSurface { id: bottomDock; dockEdge: "bottom" }

  CheatSheet {
    id: sheet
    parent: root.edge === "top" ? topDock.contentHost
      : root.edge === "left" ? leftDock.contentHost
      : root.edge === "bottom" ? bottomDock.contentHost : rightDock.contentHost
    anchors.fill: parent
    active: root.opened
    highlightPressedKeys: true
    horizontal: root.horizontal
    dockEdge: root.edge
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

  FileView {
    path: Quickshell.env("HOME") + "/.local/state/omarchy/toggles/hypr/window-no-gaps.lua"
    watchChanges: true
    printErrors: false
    onFileChanged: chromeTimer.restart()
    onLoaded: chromeTimer.restart()
    onLoadFailed: chromeTimer.restart()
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
