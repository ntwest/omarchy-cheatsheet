import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import QtQuick
import qs.Commons as Commons
import qs.Ui

// Standalone shortcut panel, docked right, top or bottom.
//
// This is the version that does not need Side Panel: its own layer surface on
// the right edge, reserving its width through the layer-shell exclusive zone
// so Hyprland retiles around it instead of letting it cover anything.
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
  readonly property bool horizontal: edge !== "right"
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
    if (["right", "top", "bottom"].indexOf(payload.edge) >= 0)
      root.edge = payload.edge;
    var height = Number(payload.heightFraction);
    if (isFinite(height) && height >= 0.15 && height <= 0.5)
      root.heightFraction = height;
    root.opened = true;
  }

  function close() {
    root.opened = false;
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

  function pageUp() {
    sheet.pageUp();
  }
  function pageDown() {
    sheet.pageDown();
  }
  function cycleEdge() {
    root.edge = root.edge === "right" ? "top" : root.edge === "top" ? "bottom" : "right";
  }

  function toggleExtraOptions() {
    sheet.toggleExtraOptions();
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

  PanelWindow {
    id: panel
    visible: root.opened
    // Top and bottom together with right make this a full-height right edge
    // strip; the bar's own exclusive zone keeps it clear of the bar.
    anchors {
      top: root.edge !== "bottom"
      bottom: root.edge !== "top"
      left: root.horizontal
      right: true
    }
    implicitHeight: root.horizontal ? Math.round(Math.max(Commons.Style.space(220), (screen ? screen.height : 1080) * root.heightFraction)) : 0
    implicitWidth: Math.round(Math.max(root.minWidth, Math.min(root.maxWidth, (screen ? screen.width : 1920) * root.widthFraction)))
    color: "transparent"
    WlrLayershell.namespace: "ntw-cheatsheet"
    WlrLayershell.layer: WlrLayer.Top
    // Never take focus: the rail exists to describe the window you are already
    // typing in, and stealing focus would change the very thing it reports.
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
    // Reserve the strip rather than float over it.
    exclusionMode: ExclusionMode.Auto

    BorderSurface {
      id: card
      anchors.fill: parent
      // The window gap on every side but the left: the windows keep their own
      // gap from the strip's edge.
      anchors.topMargin: root.windowGaps.top
      anchors.rightMargin: root.windowGaps.right
      anchors.bottomMargin: root.windowGaps.bottom
      anchors.leftMargin: root.horizontal ? root.windowGaps.left : 0
      radius: Commons.Style.cornerRadius
      color: Commons.Util.alpha(Commons.Color.background, 1.0)
      borderSpec: Commons.Border.surfaceSpec("popups", "border", Commons.Color.popups.border, Math.max(1, Commons.Style.space(2)))
      padding: Commons.Style.spacing.panelPadding

      // BorderSurface's padding only computes the insets — it does not inset
      // children — so the content has to take them as margins itself, or it
      // sits flush against the border.
      CheatSheet {
        id: sheet
        anchors.fill: parent
        anchors.leftMargin: card.contentLeftInset
        anchors.rightMargin: card.contentRightInset
        anchors.topMargin: card.contentTopInset
        anchors.bottomMargin: card.contentBottomInset
        active: root.opened
        horizontal: root.horizontal
        dockEdge: root.edge
        onDockRequested: function(edge) { root.edge = edge }
      }
    }
  }

  // general:gaps_out as CSS-style "top right bottom left". Re-read when the
  // shell's Style picks up a new value (startup and theme changes).
  Process {
    id: windowGapsProc
    command: ["hyprctl", "-j", "getoption", "general:gaps_out"]
    running: true
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try {
          var json = JSON.parse(text || "{}");
          var parts = (String(json.css || "").match(/-?\d+(?:\.\d+)?/g) || []).map(Number);
          if (parts.length === 0 && isFinite(Number(json.int)))
            parts = [Number(json.int)];
          if (parts.length === 0)
            return;
          var top = parts[0];
          var right = parts.length > 1 ? parts[1] : top;
          var bottom = parts.length > 2 ? parts[2] : top;
          var left = parts.length > 3 ? parts[3] : right;
          root.windowGaps = {
            top: top,
            right: right,
            bottom: bottom,
            left: left
          };
        } catch (e) {
          // hyprctl missing or not Hyprland: keep the previous gaps.
        }
      }
    }
  }

  Connections {
    target: Commons.Style
    function onGapsOutChanged() {
      windowGapsProc.running = true;
    }
  }
}
