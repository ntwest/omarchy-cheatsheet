import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io

Scope {
  id: root

  required property bool enabled
  readonly property bool available: enabled && Hyprland.usingLua
  readonly property string helperPath: decodeURIComponent(String(Qt.resolvedUrl("../scripts/runtime_bindings.py")).replace(/^file:\/\//, ""))
  property string owner: ""

  function release() {
    if (root.owner === "")
      return;
    // Keep the cleanup in memory. Plugin removal can delete the helper before
    // this process runs. Retire the owner even if its first refresh is pending.
    Quickshell.execDetached(["hyprctl", "eval",
      'local owner = "' + root.owner + '"\n' +
      'local state = hl._ntwCheatSheetBindings\n' +
      'if state and state.owner > owner then return end\n' +
      'for _, handle in pairs(state and state.handles or {}) do\n' +
      '  if tostring(handle) ~= "HL.Keybind(expired)" then handle:remove() end\n' +
      'end\n' +
      'hl._ntwCheatSheetBindings = { owner = owner, active = false, handles = {} }']);
    root.owner = "";
  }

  onAvailableChanged: {
    if (root.available)
      refresh.restart();
    else
      root.release();
  }

  Component.onCompleted: {
    if (root.available)
      refresh.restart();
  }
  Component.onDestruction: root.release()

  Connections {
    target: Hyprland
    function onRawEvent(event) {
      if (root.available && event.name === "configreloaded")
        refresh.restart();
    }
  }

  Timer {
    id: refresh
    interval: 100
    onTriggered: {
      if (!root.available)
        return;
      if (register.running) {
        refresh.restart();
        return;
      }
      // Omarchy unloads the previous panel before the replacement starts
      // this timer. Generate the owner at registration, after that delay.
      if (root.owner === "")
        root.owner = String(Date.now()) + String(Math.floor(Math.random() * 1e6)).padStart(6, "0");
      register.exec(["/usr/bin/python3", "-B", root.helperPath, root.owner]);
    }
  }

  Process {
    id: register
    stderr: SplitParser {
      onRead: data => console.warn("Cheat sheet runtime bindings:", data)
    }
  }
}
