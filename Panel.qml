import Quickshell
import Quickshell.Wayland
import QtQuick
import qs.Commons
import qs.Ui

// Standalone right-docked rail.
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
  // Fraction of the screen the rail takes, clamped to something readable.
  property real widthFraction: 0.10
  readonly property int minWidth: Style.space(210)
  readonly property int maxWidth: Style.space(420)

  function open(payloadJson) {
    var payload = ({})
    try { payload = JSON.parse(payloadJson || "{}") || ({}) } catch (e) { payload = ({}) }
    var fraction = Number(payload.widthFraction)
    if (isFinite(fraction) && fraction > 0.02 && fraction < 0.5) root.widthFraction = fraction
    root.opened = true
  }

  function close() {
    root.opened = false
  }

  function toggle() {
    if (root.opened) root.dismiss()
    else root.open("{}")
  }

  // Reachable as: omarchy-shell shell call ntw.cheatsheet switchTab '{}'
  // The shell only routes this while the panel is loaded, which is exactly
  // when switching tabs means anything.
  function switchTab() {
    sheet.switchTab()
  }

  function pageUp() { sheet.pageUp() }
  function pageDown() { sheet.pageDown() }

  function dismiss() {
    root.close()
    if (root.shell && typeof root.shell.hide === "function")
      root.shell.hide((root.manifest && root.manifest.id) || "ntw.cheatsheet")
  }

  PanelWindow {
    id: panel
    visible: root.opened
    // Top and bottom together with right make this a full-height right edge
    // strip; the bar's own exclusive zone keeps it clear of the bar.
    anchors { top: true; bottom: true; right: true }
    implicitWidth: Math.round(Math.max(root.minWidth,
      Math.min(root.maxWidth, (screen ? screen.width : 1920) * root.widthFraction)))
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
      anchors.margins: Style.gapsOut
      radius: Style.cornerRadius
      color: Util.alpha(Color.background, 0.97)
      borderSpec: Border.surfaceSpec("popups", "border", Color.popups.border, Math.max(1, Style.space(2)))
      padding: Style.spacing.panelPadding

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
      }
    }
  }
}
