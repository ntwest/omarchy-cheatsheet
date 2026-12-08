pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import qs.Commons as Commons

// Omarchy-style centered keyboard menu for configuring ntw.cheatsheet without a terminal.
PanelWindow {
  id: root
  property bool open: false
  property string setupScript: ""
  property bool keepSelectedTab: true
  property bool hideXf86Keys: false
  property bool keyHoverTooltips: false
  property bool followFocusedMonitor: false
  property bool showOnAllMonitors: false
  property string activeMonitorName: ""
  property int monitorCount: 1
  signal closeRequested()
  signal toggleKeepTabRequested()
  signal toggleHideXf86Requested()
  signal toggleKeyHoverTooltipsRequested()
  signal toggleFollowFocusedMonitorRequested()
  signal toggleShowOnAllMonitorsRequested()
  signal openManualRequested()

  property int selectedIndex: 0
  property string searchQuery: ""
  property string statusLine: ""
  property bool statusError: false

  readonly property var items: [
    {
      id: "bindings",
      kind: "Terminal",
      label: "Install Default Hyprland Bindings",
      detail: "Writes SUPER+CTRL+ALT hotkeys to ~/.config/hypr/cheatsheet-keyboard.lua, loads it from bindings.lua, and reloads Hyprland.",
      cmd: "bindings --apply && hyprctl reload"
    },
    {
      id: "bindings-dock",
      kind: "Terminal",
      label: "Install Default + Dock Bindings",
      detail: "Installs the default hotkeys plus SUPER+CTRL+ALT shortcuts to toggle and cycle the Omarchy Dock.",
      cmd: "bindings --include-dock --apply && hyprctl reload"
    },
    {
      id: "doctor",
      kind: "Terminal",
      label: "Check Bindings & Run Doctor",
      detail: "Verifies plugin link, bindings, Herdr, preferences, and user overrides; prints a full diagnostic report.",
      cmd: "bindings --check; rc=$?; echo; python3 {script} doctor || rc=$?; (exit $rc)"
    },
    {
      id: "rebinds-super-k",
      kind: "Terminal",
      label: "Apply Layered Chord Rebinds + Take Over Super+K",
      detail: "Applies layered chord rebinds, binds Super+K to Omarchy Cheatsheet, and moves stock Keybindings to Super+Ctrl+Alt+K.",
      cmd: "rebinds --take-over-super-k --apply && hyprctl reload"
    },
    {
      id: "rebinds",
      kind: "Terminal",
      label: "Apply Layered Chord Rebinds (Don't Take Over Super+K)",
      detail: "Optional — moves Alt+Tab, workspaces & resize onto SUPER while keeping stock Super+K (cheatsheet stays on Super+Ctrl+Alt+K).",
      cmd: "rebinds --apply && hyprctl reload"
    },
    {
      id: "herdr-apply",
      kind: "Terminal",
      label: "Enable Multi-Window Herdr Tracking",
      detail: "Switches the Omarchy Herdr launcher to cheatsheet-herdr so multiple Herdr windows track the active pane.",
      cmd: "herdr --apply && hyprctl reload"
    },
    {
      id: "herdr-restore",
      kind: "Terminal",
      label: "Restore Stock Omarchy Herdr",
      detail: "Reverts the Herdr launcher and Hyprland binding back to stock Omarchy Herdr.",
      cmd: "herdr --restore && hyprctl reload"
    },
    {
      id: "patched-herdr-build",
      kind: "Terminal",
      label: "Build & Install Patched Herdr (v0.9.5)",
      detail: "Builds patched Herdr v0.9.5 into ~/.local/bin/herdr with helpers, config & override. Do not report bugs upstream.",
      cmd: "patched-herdr --install",
      confirmPrompt: "Clone pinned ntw-omarchy-herdr-patches, build Herdr v0.9.5, and install ~/.local/bin/herdr? [y/N] "
    },
    {
      id: "patched-herdr-remove",
      kind: "Terminal",
      label: "Remove Patched Herdr & Config",
      detail: "Removes patched ~/.local/bin/herdr, helpers, config block, and override; restores stock /usr/bin/herdr.",
      cmd: "patched-herdr --remove"
    },
    {
      id: "keep-tab",
      kind: "Toggle",
      label: keepSelectedTab ? "Keep Tab on Switch: On" : "Keep Tab on Switch: Off",
      detail: "Default On. Keeps Desktop/System or a shared nested tab (like Herdr) selected; main app tabs still follow focus.",
      toggle: "keepTab"
    },
    {
      id: "hide-xf86",
      kind: "Toggle",
      label: hideXf86Keys ? "Hide XF86 Media Keys: On" : "Hide XF86 Media Keys: Off",
      detail: "When On, hides hardware XF86 media and brightness rows on Desktop and System tabs.",
      toggle: "hideXf86"
    },
    {
      id: "key-hover-tooltips",
      kind: "Toggle",
      label: keyHoverTooltips ? "Key Symbol Hover Tooltips: On" : "Key Symbol Hover Tooltips: Off",
      detail: "Default Off. When On, hovering any keycap symbol in the panel shows the key's full name.",
      toggle: "keyHoverTooltips"
    },
    {
      id: "follow-monitor",
      kind: "Toggle",
      label: followFocusedMonitor ? "Follow Focused Monitor: On" : "Follow Focused Monitor: Off",
      detail: "Default Off (pinned to one monitor; use Super+Ctrl+Alt+Shift+L to move). When On, follows focus and disables the Next Monitor key.",
      toggle: "followMonitor"
    },
    {
      id: "all-monitors",
      kind: "Toggle",
      label: showOnAllMonitors ? "Display on All Monitors: On" : "Display on All Monitors: Off",
      detail: "Default Off. When On, shows a docked panel on every monitor; Super+Ctrl+Alt+L moves only the panel on the focused monitor.",
      toggle: "allMonitors"
    },
    {
      id: "manual",
      kind: "Manual",
      label: "Open Cheatsheet Manual",
      detail: "Opens the online manual covering setup, hotkeys, layered keyboard chords, and Herdr patches.",
      toggle: "manual"
    }
  ]

  readonly property var filteredItems: {
    var q = String(searchQuery || "").trim().toLowerCase();
    if (q === "")
      return items;
    var words = q.split(/\s+/);
    var out = [];
    for (var i = 0; i < items.length; i++) {
      var it = items[i];
      var hay = (String(it.label || "") + " " + String(it.detail || "") + " " + String(it.kind || "") + " " + String(it.id || "")).toLowerCase();
      var ok = true;
      for (var w = 0; w < words.length; w++) {
        if (hay.indexOf(words[w]) < 0) {
          ok = false;
          break;
        }
      }
      if (ok)
        out.push(it);
    }
    return out;
  }

  onSearchQueryChanged: selectedIndex = 0
  onFilteredItemsChanged: {
    if (filteredItems.length === 0)
      selectedIndex = 0;
    else if (selectedIndex >= filteredItems.length)
      selectedIndex = filteredItems.length - 1;
  }

  function moveSelection(delta) {
    var listItems = filteredItems;
    if (listItems.length === 0)
      return;
    if (Math.abs(delta) === 1) {
      selectedIndex = (selectedIndex + delta + listItems.length) % listItems.length;
    } else {
      selectedIndex = Math.max(0, Math.min(listItems.length - 1, selectedIndex + delta));
    }
  }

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
      searchQuery = "";
      searchInput.text = "";
      selectedIndex = 0;
      statusLine = "";
      statusError = false;
      Qt.callLater(function() {
        if (!root.open)
          return;
        list.positionViewAtBeginning();
        searchInput.forceActiveFocus();
      });
    }
  }

  function runSelected() {
    var listItems = filteredItems;
    if (selectedIndex < 0 || selectedIndex >= listItems.length)
      return;
    var item = listItems[selectedIndex];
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
    if (item.toggle === "keyHoverTooltips") {
      root.toggleKeyHoverTooltipsRequested();
      statusError = false;
      statusLine = "Updated key symbol hover tooltips.";
      return;
    }
    if (item.toggle === "followMonitor") {
      root.toggleFollowFocusedMonitorRequested();
      statusError = false;
      statusLine = "Updated Follow Focused Monitor preference.";
      return;
    }
    if (item.toggle === "allMonitors") {
      root.toggleShowOnAllMonitorsRequested();
      statusError = false;
      statusLine = "Updated Display on All Monitors preference.";
      return;
    }
    if (item.toggle === "manual") {
      root.closeRequested();
      root.openManualRequested();
      return;
    }
    if (!item.cmd || root.setupScript === "")
      return;
    var quoted = "'" + root.setupScript.replace(/'/g, "'\\''") + "'";
    var reopenHook = "canceled=0; trap 'if [ \"$canceled\" -eq 0 ]; then nohup omarchy-shell shell call ntw.cheatsheet configure \"{\\\"open\\\":true}\" >/dev/null 2>&1 & fi' EXIT; trap 'canceled=1; exit 130' INT HUP TERM; ";
    var confirmPrefix = "";
    if (item.confirmPrompt) {
      var qPrompt = "'" + String(item.confirmPrompt).replace(/'/g, "'\\''") + "'";
      confirmPrefix = "printf '%s' " + qPrompt + "; read -r ans; case \"$ans\" in [yY]|[yY][eE][sS]) ;; *) exit 0 ;; esac; ";
    }
    var shellCmd = reopenHook + confirmPrefix + "python3 " + quoted + " " + String(item.cmd).replace(/\{script\}/g, quoted);
    root.closeRequested();
    Quickshell.execDetached([
      "omarchy-launch-floating-terminal-with-presentation",
      shellCmd
    ]);
  }

  MouseArea {
    anchors.fill: parent
    onClicked: root.closeRequested()
  }

  Item {
    id: keyScope
    anchors.fill: parent
    Keys.onEscapePressed: {
      if (searchInput.text !== "") {
        searchInput.text = "";
        root.searchQuery = "";
      } else {
        root.closeRequested();
      }
    }
    Keys.onUpPressed: function(event) {
      root.moveSelection((event.modifiers & Qt.ShiftModifier) ? -5 : -1);
    }
    Keys.onDownPressed: function(event) {
      root.moveSelection((event.modifiers & Qt.ShiftModifier) ? 5 : 1);
    }
    Keys.onPressed: function(event) {
      if (event.key === Qt.Key_PageUp) {
        root.moveSelection(-5);
        event.accepted = true;
      } else if (event.key === Qt.Key_PageDown) {
        root.moveSelection(5);
        event.accepted = true;
      } else if (event.key === Qt.Key_Home && searchInput.text === "") {
        root.selectedIndex = 0;
        event.accepted = true;
      } else if (event.key === Qt.Key_End && searchInput.text === "" && root.filteredItems.length > 0) {
        root.selectedIndex = root.filteredItems.length - 1;
        event.accepted = true;
      }
    }
    Keys.onReturnPressed: root.runSelected()
    Keys.onEnterPressed: root.runSelected()
  }

  Rectangle {
    id: card
    anchors.centerIn: parent
    width: Math.min(Commons.Style.space(580), Math.max(Commons.Style.space(340), parent.width - Commons.Style.space(48)))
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
          text: "Type to search · ↑↓ · PgUpDn ×5 · ⏎ run · Esc"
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

      Rectangle {
        id: searchBox
        width: parent.width
        height: Commons.Style.space(32)
        radius: Commons.Style.cornerRadius
        color: Commons.Util.alpha(Commons.Color.foreground, 0.06)
        border.width: 1
        border.color: searchInput.activeFocus ? Commons.Color.accent : Commons.Util.alpha(Commons.Color.foreground, 0.18)

        TextInput {
          id: searchInput
          objectName: "configureSearchInput"
          anchors.fill: parent
          anchors.leftMargin: Commons.Style.space(10)
          anchors.rightMargin: Commons.Style.space(10)
          verticalAlignment: TextInput.AlignVCenter
          color: Commons.Color.foreground
          selectionColor: Commons.Util.alpha(Commons.Color.accent, 0.35)
          selectedTextColor: Commons.Color.foreground
          font.family: Commons.Style.font.monoFamily || Commons.Style.font.family
          font.pixelSize: Commons.Style.font.body
          clip: true
          onTextChanged: root.searchQuery = text
          Keys.onEscapePressed: {
            if (text !== "") {
              text = "";
              root.searchQuery = "";
            } else {
              root.closeRequested();
            }
          }
          Keys.onUpPressed: function(event) {
            root.moveSelection((event.modifiers & Qt.ShiftModifier) ? -5 : -1);
          }
          Keys.onDownPressed: function(event) {
            root.moveSelection((event.modifiers & Qt.ShiftModifier) ? 5 : 1);
          }
          Keys.onPressed: function(event) {
            if (event.key === Qt.Key_PageUp) {
              root.moveSelection(-5);
              event.accepted = true;
            } else if (event.key === Qt.Key_PageDown) {
              root.moveSelection(5);
              event.accepted = true;
            } else if (event.key === Qt.Key_Home && text === "") {
              root.selectedIndex = 0;
              event.accepted = true;
            } else if (event.key === Qt.Key_End && text === "" && root.filteredItems.length > 0) {
              root.selectedIndex = root.filteredItems.length - 1;
              event.accepted = true;
            }
          }
          Keys.onReturnPressed: root.runSelected()
          Keys.onEnterPressed: root.runSelected()

          Text {
            anchors.fill: parent
            verticalAlignment: Text.AlignVCenter
            text: "Search configuration…"
            textFormat: Text.PlainText
            color: Commons.Color.foreground
            opacity: 0.45
            font: searchInput.font
            visible: searchInput.text === ""
          }
        }
      }

      ListView {
        id: list
        width: parent.width
        height: Math.min(Math.max(contentHeight, Commons.Style.space(42)), Math.max(Commons.Style.space(240), root.height - Commons.Style.space(190)))
        clip: true
        spacing: Commons.Style.space(2)
        model: root.filteredItems
        currentIndex: root.selectedIndex
        onCurrentIndexChanged: positionViewAtIndex(currentIndex, ListView.Contain)

        Text {
          anchors.centerIn: parent
          visible: root.filteredItems.length === 0
          text: "No matching configuration items"
          textFormat: Text.PlainText
          color: Commons.Color.foreground
          opacity: 0.55
          font.family: Commons.Style.font.family
          font.pixelSize: Commons.Style.font.body
        }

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

            Item {
              width: parent.width
              height: Math.max(rowLabel.implicitHeight, rowKind.implicitHeight)

              Text {
                id: rowLabel
                anchors.left: parent.left
                anchors.right: rowKind.left
                anchors.rightMargin: Commons.Style.space(8)
                anchors.verticalCenter: parent.verticalCenter
                text: String(rowItem.modelData.label || "")
                textFormat: Text.PlainText
                color: rowItem.selected ? Commons.Color.accent : Commons.Color.foreground
                font.family: Commons.Style.font.family
                font.pixelSize: Commons.Style.font.body
                font.bold: rowItem.selected
                elide: Text.ElideRight
              }

              Text {
                id: rowKind
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                text: String(rowItem.modelData.kind || "")
                textFormat: Text.PlainText
                color: rowItem.selected ? Commons.Color.accent : Commons.Color.foreground
                opacity: rowItem.selected ? 0.85 : 0.45
                font.family: Commons.Style.font.monoFamily || Commons.Style.font.family
                font.pixelSize: Commons.Style.font.caption
              }
            }

            Text {
              width: parent.width
              text: String(rowItem.modelData.detail || "")
              textFormat: Text.PlainText
              color: Commons.Color.foreground
              opacity: 0.68
              font.family: Commons.Style.font.family
              font.pixelSize: Commons.Style.font.caption
              wrapMode: Text.WordWrap
              maximumLineCount: 2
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
