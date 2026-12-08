pragma Singleton
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import QtQuick
import "../lib/HelperResponse.js" as Response
import "../lib/RuntimePaths.js" as Paths

// One helper pipeline and event subscription for all visible renderers.
Item {
  id: root
  property var clients: []
  readonly property bool active: clients.length > 0
  property string helper: Paths.helper(
    Quickshell.env("HOME"),
    Quickshell.env("XDG_CONFIG_HOME"),
    Qt.resolvedUrl("../helper/shortcuts.py"),
    Quickshell.env("CHEATSHEET_HELPER")
  )
  readonly property string herdrSocketPath: Paths.herdrSocket(Quickshell.env("HOME"), Quickshell.env("XDG_CONFIG_HOME"), Quickshell.env("HERDR_SOCKET_PATH"))
  property var windowSource: ToplevelManager
  property int helperTimeoutMs: 15000
  readonly property bool busy: currentRequest.running || paneRequest.running
  property bool loading: false
  property bool refreshQueued: false
  property int contextGeneration: 0
  property int requestGeneration: 0
  property var requestWindow: null
  property string pendingCurrent: ""
  // Commit data and context together so consumers never combine two requests.
  property var snapshot: null
  property bool hideXf86Keys: false

  function setActive(client, enabled) {
    var next = clients.filter(function(entry) { return entry !== client; });
    if (enabled)
      next.push(client);
    clients = next;
  }

  function snapshotIsCurrent() {
    return active && snapshot !== null && snapshot.generation === contextGeneration &&
      snapshot.contextWindow === windowSource.activeToplevel;
  }

  function refresh() {
    if (!active)
      return;
    // The helper can take a few seconds. Dropping a request that lands mid-call
    // leaves whatever was on screen before, which is how a reopen could show
    // stale content; queue it and run once the current call returns instead.
    if (busy) {
      refreshQueued = true;
      return;
    }
    refreshQueued = false;
    focusDebounce.stop();
    loading = true;
    requestWindow = windowSource.activeToplevel;
    requestGeneration = contextGeneration;
    pendingCurrent = "";
    currentRequest.start([helper, "current"]);
  }

  function contextChanged() {
    contextGeneration++;
    if (active)
      focusDebounce.restart();
  }

  function requestIsCurrent() {
    return active && requestGeneration === contextGeneration &&
      requestWindow === windowSource.activeToplevel;
  }

  function receiveCurrent(raw) {
    if (!requestIsCurrent()) {
      refreshQueued = active;
      return;
    }
    var data = Response.parse(raw);
    var entries = Array.isArray(data.layers) && data.layers.length ? data.layers : [data];
    var hasHerdr = entries.some(function(entry) {
      return entry && entry.app && entry.app.key === "tui:herdr";
    });
    // New helpers resolve the pane in the window's session and report how.
    // Keep the snapshot lookup for older helpers without that information.
    var paneId = String(data.paneId || "");
    if (hasHerdr && paneId === "" && !data.paneSource) {
      pendingCurrent = raw;
      paneRequest.start(["herdr", "api", "snapshot"]);
    } else {
      publishCurrent(raw, hasHerdr && !paneId ? null : requestWindow, paneId);
    }
  }

  function receivePane(raw) {
    if (!requestIsCurrent()) {
      refreshQueued = active;
      return;
    }
    var result = Response.parse(raw).result || {};
    var paneId = String((result.snapshot || {}).focused_pane_id || "");
    // An unavailable pane ID must not turn all herdr panes into one context.
    publishCurrent(pendingCurrent, paneId !== "" ? requestWindow : null, paneId);
  }

  function finishRefresh() {
    if (busy)
      return;
    loading = false;
    if (refreshQueued) {
      refreshQueued = false;
      refresh();
    }
  }

  function publishCurrent(raw, window, paneId) {
    var data = Response.parse(raw);
    loading = false;
    snapshot = { data: data, window: window, contextWindow: requestWindow, paneId: paneId, generation: contextGeneration };
    if (Response.layers(data).some(function(entry) { return entry.status === "pending" && entry.app; }))
      pollTimer.start();
    else
      pollTimer.stop();
  }

  function relookup(key) {
    if (!snapshotIsCurrent() || !key)
      return;
    var next = Response.layers(snapshot.data);
    var index = next.findIndex(function(entry) { return entry.app && entry.app.key === key; });
    if (index < 0 || next[index].status === "pending")
      return;
    Quickshell.execDetached([helper, "lookup", key, "--force", "--background"]);
    next[index] = { app: next[index].app, status: "pending", error: "", source: next[index].source, sections: [] };
    var data = Object.assign({}, snapshot.data, { layers: next });
    snapshot = { data: data, window: snapshot.window, contextWindow: snapshot.contextWindow, paneId: snapshot.paneId, generation: snapshot.generation };
    pollTimer.start();
  }

  function interactiveUpdate(key) {
    if (!key)
      return;
    Quickshell.execDetached([helper, "interactive-update", key]);
  }

  function interactiveCustomize(key) {
    var args = [helper, "interactive-customize"];
    if (key)
      args.push("--key", String(key));
    Quickshell.execDetached(args);
  }

  onActiveChanged: {
    contextGeneration++;
    herdrEvents.connected = active;
    if (active) {
      refresh();
    } else {
      pollTimer.stop();
      focusDebounce.stop();
      herdrReconnect.stop();
      refreshQueued = false;
      loading = false;
    }
  }

  HelperRequest {
    id: currentRequest
    timeoutMs: root.helperTimeoutMs
    onFinished: function(output, error) {
      root.receiveCurrent(error === "" ? output : JSON.stringify(Response.failure(error)));
      root.finishRefresh();
    }
  }

  HelperRequest {
    id: paneRequest
    timeoutMs: 2000
    onFinished: function(output, error) {
      root.receivePane(error === "" ? output : "{}");
      root.finishRefresh();
    }
  }

  function receiveEvent(line) {
    var message = null;
    try {
      message = JSON.parse(line);
    } catch (e) {
      return;
    }
    if (message && message.error)
      console.warn("ntw.cheatsheet: herdr refused the event subscription: " + JSON.stringify(message.error));
    if (message && message.event && root.active) {
      const event = String(message.event);
      const paneId = String((message.data || {}).pane_id || "");
      const changesDisplayedPane = root.snapshot && root.snapshot.paneId !== "" &&
        root.snapshot.paneId === paneId && /^pane\.(agent_detected|exited)$/.test(event);
      if (/^(workspace|tab|pane)\.focused$/.test(event) || changesDisplayedPane)
        root.contextChanged();
      else
        focusDebounce.restart();
    }
  }

  // Follow focus: the whole point of the rail is that it tracks whatever you
  // just switched to. Debounced so a burst of focus changes costs one call.
  Connections {
    target: root.windowSource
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
  Socket {
    id: herdrEvents
    path: root.herdrSocketPath
    parser: SplitParser {
      onRead: line => root.receiveEvent(line)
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

}
