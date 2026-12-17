import Quickshell
import QtQuick
import "Plugin/service" as Services

ShellRoot {
  id: root

  QtObject {
    id: windows
    property var activeToplevel: null
  }

  function check(condition, message) {
    if (!condition)
      throw new Error(message);
  }

  function run() {
    try {
      const service = Services.ShortcutService;
      service.helper = "/usr/bin/true";
      service.windowSource = windows;
      service.setActive(root, true);
      check(service.busy, "activation starts a helper request");

      const generation = service.contextGeneration;
      service.receiveEvent("{broken");
      service.receiveEvent("null");
      service.receiveEvent('{"event":"pane.renamed","data":{"pane_id":"background"}}');
      check(!service.refreshQueued && service.contextGeneration === generation,
            "invalid and unrelated events leave the request alone");
      service.receiveEvent('{"event":"pane.exited","data":{"pane_id":"background"}}');
      check(service.refreshQueued && service.contextGeneration === generation,
            "background pane exit queues a refresh without invalidating the current request");

      const first = '{"supportsNoHyprland":true,"hyprland":[{"shortcuts":[]}]}';
      service.receiveCurrent(first);
      const cached = service.cachedHyprland;
      check(service.helperSupportsNoHyprland && cached.length === 1, "helper enables and fills the cache");
      service.receiveCurrent('{"hyprland":[]}');
      check(service.snapshot.data.hyprland.length === 0 && service.cachedHyprland === cached,
            "an explicit empty list is published without replacing the cache");
      service.receiveCurrent('{}');
      check(service.snapshot.data.hyprland === cached, "an omitted list reuses the cache");
      service.setActive(root, false);
      service.receiveEvent('{"event":"workspace.focused"}');
      check(service.contextGeneration === generation + 1, "inactive service ignores focus events");
      console.log("ShortcutService characterization passed");
      Qt.exit(0);
    } catch (error) {
      console.error(error);
      Qt.exit(1);
    }
  }

  Component.onCompleted: Qt.callLater(run)
}
