pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import qs.Commons as Commons

// Omarchy-style centered keyboard menu for configuring ntw.cheatsheet without a terminal.
PanelWindow {
  id: root
  property bool open: false
  property string setupScript: ""
  property bool keepSelectedTab: true
  property bool hideXf86Keys: false
  property bool transparent: false
  signal closeRequested()
  signal toggleKeepTabRequested()
  signal toggleHideXf86Requested()
  signal toggleTransparencyRequested()
  signal openManualRequested()

  property int selectedIndex: 0
  property string statusLine: ""
  property bool statusError: false
  property bool busy: false
  property string pendingReload: ""

  readonly property var items: [
    { id: "bindings", label: "Install Default Hyprland Bindings", detail: "Add SUPER+CTRL+ALT hotkeys to bindings.lua & reload", cmd: ["bindings", "--apply"], reload: true },
    { id: "bindings-dock", label: "Install Default + Dock Bindings", detail: "Include Omarchy Dock visibility & position hotkeys", cmd: ["bindings", "--include-dock", "--apply"], reload: true },
    { id: "doctor", label: "Check Bindings & Run Doctor", detail: "Open full diagnostics report in a floating terminal", terminal: true },
    { id: "rebinds", label: "Apply Layered Chord Rebinds", detail: "Write shared-keyboard.lua (SUPER desktop, Ctrl+Alt Herdr)", cmd: ["rebinds", "--apply"], reload: true },
    { id: "herdr-apply", label: "Enable Multi-Window Herdr Tracking", detail: "Switch Omarchy Herdr launcher to cheatsheet-herdr", cmd: ["herdr", "--apply"], reload: true },
    { id: "herdr-restore", label: "Restore Stock Omarchy Herdr", detail: "Undo cheatsheet-herdr launcher & binding", cmd: ["herdr", "--restore"], reload: true },
    { id: "desktop-app", label: "Install in Omarchy App Launcher", detail: "Add Cheatsheet Configuration to Super+Space app launcher", cmd: ["desktop-app", "--apply"], reload: false },
    { id: "keep-tab", label: keepSelectedTab ? "Keep Tab on Switch: On" : "Keep Tab on Switch: Off", detail: "Stay on the current app tab when focus changes", toggle: "keepTab" },
    { id: "hide-xf86", label: hideXf86Keys ? "Hide XF86 Media Keys: On" : "Hide XF86 Media Keys: Off", detail: "Hide dedicated hardware media rows on Desktop/System", toggle: "hideXf86" },
    { id: "transparent", label: transparent ? "Panel Transparency: On" : "Panel Transparency: Off", detail: "Toggle translucent card background", toggle: "transparent" },
    { id: "manual", label: "Open Cheatsheet Manual", detail: "https://ntwest.github.io/omarchy-cheatsheet/", toggle: "manual" }
  ]

  visible: root.open
  anchors {
    top: true
    bottom: true
    left: true
    right: true
  }
  color: "transparent"
  WlrLayershell.namespace: "ntw-cheatsheet-configure"
  WlrLayershell.layer: WlrLayer.Overlay
  WlrLayershell.keyboardFocus: root.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
  exclusionMode: ExclusionMode.Ignore

  onOpenChanged: {
    if (open) {
      selectedIndex = 0;
      statusLine = "";
      statusError = false;
      Qt.callLater(function() { keyScope.forceActiveFocus(); });
    }
  }

  function runSelected() {
    if (busy || selectedIndex < 0 || selectedIndex >= items.length)
      return;
    var item = items[selectedIndex];
    if (item.toggle === "keepTab") {
      root.toggleKeepTabRequested();
      statusError = false;
      statusLine = "Updated Keep Tab preference.";
      return;
    }
    if (item.toggle === "hideXf86") {
      root.toggleHideXf86Requested();
      statusError = false;
      statusLine = "Updated XF86 visibility preference.";
      return;
    }
    if (item.toggle === "transparent") {
      root.toggleTransparencyRequested();
      statusError = false;
      statusLine = "Updated panel transparency.";
      return;
    }
    if (item.toggle === "manual") {
      root.closeRequested();
      root.openManualRequested();
      return;
    }
    if (item.terminal === true && root.setupScript !== "") {
      var quoted = "'" + root.setupScript.replace(/'/g, "'\\''") + "'";
      root.closeRequested();
      Quickshell.execDetached([
        "omarchy-launch-floating-terminal-with-presentation",
        "python3 " + quoted + " bindings --check; echo; python3 " + quoted + " doctor"
      ]);
      return;
    }
    if (!item.cmd || root.setupScript === "")
      return;
    busy = true;
    statusError = false;
    statusLine = "Running " + item.label + "…";
    pendingReload = item.reload ? "yes" : "";
    actionProc.command = ["python3", root.setupScript].concat(item.cmd);
    actionProc.running = true;
  }

  Process {
    id: actionProc
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var lines = String(text || "").trim().split("\n").filter(function(l) { return l.trim() !== ""; });
        if (lines.length > 0)
          root.statusLine = lines[lines.length - 1].trim();
      }
    }
    stderr: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var err = String(text || "").trim();
        if (err !== "")
          root.statusLine = err.split("\n")[0].trim();
      }
    }
    onExited: function(code) {
      root.busy = false;
      root.statusError = code !== 0;
      if (code === 0 && root.pendingReload === "yes") {
        root.pendingReload = "";
        reloadProc.running = true;
      } else if (code === 0 && root.statusLine === "") {
        root.statusLine = "Done.";
      }
    }
  }

  Process {
    id: reloadProc
    command: ["hyprctl", "reload"]
    running: false
    onExited: function(code) {
      if (code === 0)
        root.statusLine = (root.statusLine ? root.statusLine + " · " : "") + "Hyprland reloaded.";
    }
  }

  MouseArea {
    anchors.fill: parent
    onClicked: root.closeRequested()
  }

  Item {
    id: keyScope
    anchors.fill: parent
    focus: root.open
    Keys.onEscapePressed: root.closeRequested()
    Keys.onUpPressed: root.selectedIndex = (root.selectedIndex - 1 + root.items.length) % root.items.length
    Keys.onDownPressed: root.selectedIndex = (root.selectedIndex + 1) % root.items.length
    Keys.onReturnPressed: root.runSelected()
    Keys.onEnterPressed: root.runSelected()
  }

  Rectangle {
    id: card
    anchors.centerIn: parent
    width: Math.min(Commons.Style.space(520), Math.max(Commons.Style.space(320), parent.width - Commons.Style.space(48)))
    height: Math.min(cardCol.implicitHeight + Commons.Style.space(24), parent.height - Commons.Style.space(64))
    radius: Commons.Style.cornerRadius
    color: Commons.Color.background
    border.width: Math.max(1, Commons.Style.borderWidth)
    border.color: Commons.Color.accent

    MouseArea {
      anchors.fill: parent
    }

    Column {
      id: cardCol
      anchors.left: parent.left
      anchors.right: parent.right
      anchors.top: parent.top
      anchors.margins: Commons.Style.space(12)
      spacing: Commons.Style.space(8)

      Item {
        width: parent.width
        height: Math.max(titleText.implicitHeight, titleHint.implicitHeight)

        Text {
          id: titleText
          anchors.left: parent.left
          anchors.right: titleHint.left
          anchors.rightMargin: Commons.Style.space(8)
          anchors.verticalCenter: parent.verticalCenter
          text: "Cheatsheet Configuration"
          textFormat: Text.PlainText
          color: Commons.Color.accent
          font.family: Commons.Style.font.family
          font.pixelSize: Commons.Style.font.subtitle
          font.bold: true
          elide: Text.ElideRight
        }

        Text {
          id: titleHint
          anchors.right: parent.right
          anchors.verticalCenter: parent.verticalCenter
          text: "↑↓ move · ⏎ run · Esc close"
          textFormat: Text.PlainText
          color: Commons.Color.foreground
          opacity: 0.55
          font.family: Commons.Style.font.monoFamily || Commons.Style.font.family
          font.pixelSize: Commons.Style.font.caption
        }
      }

      Rectangle {
        width: parent.width
        height: 1
        color: Commons.Color.foreground
        opacity: 0.14
      }

      ListView {
        id: list
        width: parent.width
        height: Math.min(contentHeight, Math.max(Commons.Style.space(240), root.height - Commons.Style.space(150)))
        clip: true
        spacing: Commons.Style.space(2)
        model: root.items
        currentIndex: root.selectedIndex
        onCurrentIndexChanged: positionViewAtIndex(currentIndex, ListView.Contain)

        delegate: Rectangle {
          id: rowItem
          required property int index
          required property var modelData
          readonly property bool selected: index === root.selectedIndex
          width: list.width
          height: rowCol.implicitHeight + Commons.Style.space(10)
          radius: Commons.Style.cornerRadius
          color: selected ? Commons.Util.alpha(Commons.Color.accent, 0.16)
            : rowMouse.containsMouse ? Commons.Util.alpha(Commons.Color.foreground, 0.06) : "transparent"
          border.width: selected ? 1 : 0
          border.color: Commons.Util.alpha(Commons.Color.accent, 0.55)

          Column {
            id: rowCol
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            anchors.leftMargin: Commons.Style.space(10)
            anchors.rightMargin: Commons.Style.space(10)
            spacing: Commons.Style.space(1)

            Text {
              width: parent.width
              text: String(rowItem.modelData.label || "")
              textFormat: Text.PlainText
              color: rowItem.selected ? Commons.Color.accent : Commons.Color.foreground
              font.family: Commons.Style.font.family
              font.pixelSize: Commons.Style.font.body
              font.bold: rowItem.selected
              elide: Text.ElideRight
            }

            Text {
              width: parent.width
              text: String(rowItem.modelData.detail || "")
              textFormat: Text.PlainText
              color: Commons.Color.foreground
              opacity: 0.62
              font.family: Commons.Style.font.family
              font.pixelSize: Commons.Style.font.caption
              elide: Text.ElideRight
            }
          }

          MouseArea {
            id: rowMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onEntered: root.selectedIndex = rowItem.index
            onClicked: {
              root.selectedIndex = rowItem.index;
              root.runSelected();
            }
          }
        }
      }

      Rectangle {
        visible: root.statusLine !== ""
        width: parent.width
        height: statusText.implicitHeight + Commons.Style.space(10)
        radius: Commons.Style.cornerRadius
        color: Commons.Util.alpha(root.statusError ? Commons.Color.foreground : Commons.Color.accent, 0.10)
        border.width: 1
        border.color: Commons.Util.alpha(root.statusError ? Commons.Color.foreground : Commons.Color.accent, 0.35)

        Text {
          id: statusText
          anchors.fill: parent
          anchors.margins: Commons.Style.space(5)
          text: root.statusLine
          textFormat: Text.PlainText
          color: Commons.Color.foreground
          font.family: Commons.Style.font.monoFamily || Commons.Style.font.family
          font.pixelSize: Commons.Style.font.caption
          wrapMode: Text.WordWrap
        }
      }
    }
  }
}
