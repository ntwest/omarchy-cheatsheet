import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import QtQuick
import QtTest
import qs.Commons
import "Plugin" as Plugin
import "SidePanel" as Host

ShellRoot {
  id: root
  property bool testsReady: false
  property var service: null
  property int saves: 0
  Window {
    width: 1
    height: 1
    visible: true
    color: "transparent"
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
    Item { id: scene; width: 1000; height: 1000 }
  }
  property var windowA: null
  property var windowB: null
  Component { id: windowComponent; QtObject { property string title: "" } }
  QtObject {
    id: windows
    property var activeToplevel: null
    property var toplevels: ({ values: [] })
  }
  FileView {
    id: planFile
    path: Quickshell.env("CHEATSHEET_TEST_PLAN")
    blockLoading: true
    onSaved: root.saves++
  }
  FileView {
    id: callsFile
    path: Quickshell.env("CHEATSHEET_TEST_CALLS")
    blockLoading: true
  }
  Component {
    id: hostComponent
    Host.SidePanel {
      cacheRoot: ""
      statePath: ""
      // Keep the installed host's loader/lifecycle; replace its external catalog calls.
      function refreshPluginCatalog() {}
      bar: QtObject {
        property QtObject shell: QtObject {
          property QtObject pluginRegistry: QtObject {
            property int registryRevision: 0
            property var installedPlugins: ({
              "ntw.cheatsheet": { id: "ntw.cheatsheet", __sourceDir: Quickshell.env("CHEATSHEET_TEST_PLUGIN_ROOT"),
                entryPoints: { sidePanelPage: "SidePanelPage.qml" } }
            })
            signal pluginsChanged()
            signal localPluginChanged(string pluginId)
            function resolveEnabledId(id) { return String(id) }
            function isEnabled(id) { return String(id) === "ntw.cheatsheet" }
          }
          function updateEntryInline(pluginId, entry) {}
        }
      }
    }
  }
  TestCase {
    id: suite
    name: "CheatSheetRuntime"
    when: root.testsReady
    property var sheet: null
    property var extra: null
    property var host: null
    property var panel: null
    readonly property var chain: ["tui:codex", "tui:herdr", "app:foot"]
    function expect(value, message) {
      if (!value) console.error("RUNTIME_FAILURE: " + message);
      verify(value, message);
    }
    function eq(actual, expected, message) {
      if (actual !== expected) console.error("RUNTIME_FAILURE: " + message + ": " + actual + " != " + expected);
      compare(actual, expected, message);
    }
    function until(predicate, message, timeout) {
      var end = Date.now() + (timeout || 3000);
      while (!predicate() && Date.now() < end) wait(10);
      expect(predicate(), typeof message === "function" ? message() : message);
    }
    function data(keys) {
      return { layers: (keys || chain).map(function(key) {
        return { app: { key: key, name: key, kind: "tui" }, status: "ready",
          sections: [{ title: "Keys", shortcuts: [{ keys: "Ctrl + PageDown", action: "Next page" }] }] };
      }), hyprland: [{ shortcuts: [{ keys: "SUPER + K", action: "Cheat sheet" }] }] };
    }
    function writePlan(current, pane) {
      planFile.setText(JSON.stringify({
        current: Object.assign({ output: JSON.stringify(data()) }, current || {}),
        pane: Object.assign({ output: JSON.stringify({ result: { snapshot: { focused_pane_id: "pane-A" } } }) }, pane || {})
      }));
      planFile.waitForJob();
    }
    function calls(stage) {
      callsFile.reload();
      callsFile.waitForJob();
      var text = callsFile.text().trim();
      return text ? text.split("\n").map(JSON.parse).filter(function(call) { return call.stage === stage; }).length : 0;
    }
    function refresh() {
      var before = root.service.snapshot;
      sheet.refresh();
      until(function() { return !root.service.loading && root.service.snapshot !== before; }, "refresh completed");
    }
    function apply(window, paneId, keys) {
      windows.activeToplevel = window;
      root.service.requestWindow = window;
      root.service.publishCurrent(JSON.stringify(data(keys)), window, paneId || "");
    }
    function init() {
      root.windowA = windowComponent.createObject(root, { title: "First terminal" });
      root.windowB = windowComponent.createObject(root, { title: "Second terminal" });
      windows.toplevels = { values: [windowA, windowB] };
      windows.activeToplevel = windowA;
      var component = Qt.createComponent("file:" + Quickshell.env("CHEATSHEET_TEST_PLUGIN_ROOT") + "/CheatSheet.qml");
      expect(component.status === Component.Ready, component.errorString());
      sheet = createTemporaryObject(component, scene, { width: 260, height: 900 });
      expect(sheet !== null, "renderer created");
      root.service = sheet.shortcutService;
      root.service.windowSource = windows;
      root.service.helper = Quickshell.env("CHEATSHEET_TEST_HELPER");
      root.service.helperTimeoutMs = 15000;
      windows.activeToplevel = windowA;
      writePlan();
      sheet.active = true;
      until(function() { return !root.service.loading && sheet.layers.length === 3; }, "initial helper and pane query completed");
    }
    function cleanup() {
      if (host) { host.close(); host.destroy(); host = null; }
      if (panel) { panel.close(); panel.destroy(); panel = null; }
      if (extra) { extra.active = false; extra.destroy(); extra = null; }
      if (sheet) { sheet.active = false; sheet.destroy(); sheet = null; }
      wait(20);
      until(function() { return !root.service.busy; }, "requests drained after close");
      eq(root.service.clients.length, 0, "all view registrations released");
    }
    function cleanupTestCase() {
      root.service.windowSource = ToplevelManager;
    }
    function test_window_and_pane_memory() {
      apply(windowA, "pane-A"); sheet.setTab(1);
      apply(windowB, "pane-A"); eq(sheet.tab, 0, "new window fallback"); sheet.setTab(3);
      apply(windowA, "pane-B"); eq(sheet.tab, 0, "new pane fallback"); sheet.setTab(2);
      apply(windowA, "pane-A"); eq(sheet.tab, 1, "first window and pane restored");
      apply(windowA, "pane-B"); eq(sheet.tab, 2, "second pane restored");
      apply(windowB, "pane-A"); eq(sheet.tab, 3, "second window restored");
    }
    function test_tab_identity_and_temporary_fallback() {
      sheet.setTab(1);
      apply(windowA, "pane-A", ["tui:herdr", "app:foot"]); eq(sheet.tab, 0, "reordered choice follows identity");
      apply(windowA, "pane-A", ["app:foot"]); eq(sheet.tab, 0, "missing choice falls back");
      apply(windowA, "pane-A"); eq(sheet.tab, 1, "returning choice restored");
      sheet.setTab(3);
      apply(windowA, "pane-A", ["app:foot"]); eq(sheet.tab, 1, "Desktop survives fewer layers");
    }
    function test_title_changes_and_close_reopen() {
      sheet.setTab(2);
      windowA.title = "Renamed terminal";
      refresh(); eq(sheet.tab, 2, "title change preserves choice");
      sheet.active = false;
      sheet.active = true;
      until(function() { return !root.service.loading; }, "reopened");
      eq(sheet.tab, 2, "reopen preserves choice");
    }
    function test_unknown_pane_cannot_overwrite_memory() {
      sheet.setTab(1);
      writePlan({}, { output: "null" });
      refresh(); eq(sheet.displayedWindow, null, "unknown pane has no save context");
      sheet.setTab(3);
      writePlan(); refresh(); eq(sheet.tab, 1, "ambiguous choice did not overwrite memory");
    }
    function test_view_state_and_lifetime_are_independent() {
      extra = createTemporaryObject(Qt.createComponent("file:" + Quickshell.env("CHEATSHEET_TEST_PLUGIN_ROOT") + "/CheatSheet.qml"), scene, { horizontal: true, width: 900, height: 220 });
      var before = calls("current");
      extra.active = true;
      eq(calls("current"), before, "second view reuses current snapshot");
      sheet.setTab(1); eq(extra.tab, 0, "selection stays local");
      sheet.toggleExtraOptions(); expect(!extra.extraOptionsExpanded, "options stay local");
      sheet.active = false; expect(root.service.active, "second view keeps service alive");
      extra.destroy(); extra = null;
      until(function() { return !root.service.active; }, "destroying last view releases service");
    }
    function test_slow_request_queues_one_refresh() {
      writePlan({ delayMs: 400 });
      var before = calls("current");
      sheet.refresh();
      until(function() { return calls("current") === before + 1; }, "slow helper started");
      sheet.refresh(); sheet.refresh();
      until(function() { return calls("current") === before + 2 && !root.service.loading; }, "one queued request completed");
      eq(calls("current"), before + 2, "queue coalesced");
    }
    function test_pane_query_serializes_refresh() {
      writePlan({}, { delayMs: 400 });
      var paneBefore = calls("pane");
      var currentBefore = calls("current");
      sheet.refresh();
      until(function() { return calls("pane") === paneBefore + 1; }, "pane query started");
      sheet.refresh();
      eq(calls("current"), currentBefore + 1, "pane query blocks next helper");
      until(function() { return calls("current") === currentBefore + 2 && !root.service.loading; }, "queued full pipeline completed");
    }
    function test_stale_helper_response_is_rejected() {
      writePlan({ delayMs: 400 });
      var previous = root.service.snapshot;
      var before = calls("current");
      sheet.refresh();
      until(function() { return calls("current") === before + 1; }, "helper captured old context");
      windows.activeToplevel = windowB;
      sheet.setTab(3);
      until(function() { return root.service.snapshot !== previous; }, "new context published");
      eq(root.service.snapshot.window, windowB, "only new window published");
      windows.activeToplevel = windowA;
      until(function() { return root.service.snapshot.window === windowA && !root.service.loading; }, "returned to first window");
      eq(sheet.tab, 0, "click during focus change did not save old window");
    }
    function test_stale_pane_response_is_rejected() {
      writePlan({}, { delayMs: 400 });
      var before = calls("pane");
      var previous = root.service.snapshot;
      sheet.refresh();
      until(function() { return calls("pane") === before + 1; }, "old pane query started");
      writePlan({}, { output: JSON.stringify({ result: { snapshot: { focused_pane_id: "pane-B" } } }) });
      root.service.receiveEvent(JSON.stringify({ event: "pane.focused", data: { pane_id: "pane-B" } }));
      until(function() { return root.service.snapshot !== previous; }, "focused pane published");
      eq(sheet.displayedPaneId, "pane-B", "late old pane identity rejected");
    }
    function test_background_events_do_not_invalidate_but_active_events_do() {
      var generation = root.service.contextGeneration;
      root.service.receiveEvent(JSON.stringify({ event: "pane.agent_detected", data: { pane_id: "background" } }));
      eq(root.service.contextGeneration, generation, "background activity does not cancel");
      for (var event of ["pane.agent_detected", "pane.exited", "pane.focused"]) {
        root.service.receiveEvent(JSON.stringify({ event: event, data: { pane_id: "pane-A" } }));
        expect(root.service.contextGeneration > generation, "active event invalidates: " + event);
        generation = root.service.contextGeneration;
      }
    }
    function test_closing_discards_late_output() {
      writePlan({ delayMs: 300 });
      var before = calls("current");
      sheet.refresh();
      until(function() { return calls("current") > before; }, "slow request started");
      var previous = root.service.snapshot;
      sheet.active = false;
      until(function() { return !root.service.busy; }, "closed request drained");
      eq(root.service.snapshot, previous, "closed view did not accept late output");
      expect(!root.service.refreshQueued, "closed view did not queue another request");
    }
    function test_ordinary_window_needs_no_pane_query() {
      var before = calls("pane");
      writePlan({ output: JSON.stringify(data(["app:brave"])) }); refresh();
      eq(calls("pane"), before, "ordinary app avoids pane command");
      eq(sheet.displayedWindow, windowA, "ordinary window identity retained");
    }
    function test_helper_failure_and_recovery_data() {
      return [
        { tag: "missing", command: "missing", response: {}, error: "start" },
        { tag: "not executable", command: "not executable", response: {}, error: "start" },
        { tag: "timeout", response: { delayMs: 1500 }, error: "timed out" },
        { tag: "nonzero", response: { exitCode: 7 }, error: "7" },
        { tag: "empty", response: { output: "" }, error: "helper output" },
        { tag: "null", response: { output: "null" }, error: "helper output" },
        { tag: "invalid JSON", response: { output: "{" }, error: "helper output" },
        { tag: "invalid nested data", response: { output: '{"layers":[{"sections":[{"shortcuts":[null]}]}]}' }, error: "helper output" }
      ];
    }
    function test_helper_failure_and_recovery(row) {
      writePlan(row.response);
      root.service.helperTimeoutMs = 400;
      if (row.command === "missing") root.service.helper += ".missing";
      if (row.command === "not executable") root.service.helper = Quickshell.env("CHEATSHEET_TEST_NOT_EXECUTABLE");
      refresh();
      eq(sheet.status, "failed", "failure is visible: " + row.tag);
      expect(sheet.errorText.indexOf(row.error) >= 0, "failure has useful detail: " + row.tag + ": " + sheet.errorText);
      root.service.helper = Quickshell.env("CHEATSHEET_TEST_HELPER");
      writePlan(); refresh(); eq(sheet.status, "ready", "recovered after " + row.tag);
    }
    function test_helper_error_remains_visible_on_desktop_tab() {
      var ordinary = JSON.stringify(data(["app:test"]));
      writePlan({ output: ordinary }); refresh();
      sheet.setTab(sheet.layers.length);
      writePlan({ exitCode: 7 }); refresh();
      eq(sheet.status, "failed", "helper failure is visible even with Desktop remembered");
      expect(sheet.errorText.indexOf("7") >= 0, "Desktop shows helper error detail");
      writePlan({ output: ordinary }); refresh();
      eq(sheet.tab, sheet.layers.length, "recovery preserves Desktop selection");
      eq(sheet.errorText, "", "recovery clears global failure");
    }
    function test_paging_uses_real_viewports_data() {
      return [{ tag: "rail", horizontal: false }, { tag: "top/bottom", horizontal: true }];
    }
    function test_paging_uses_real_viewports(row) {
      sheet.horizontal = row.horizontal;
      sheet.width = row.horizontal ? 1200 : 260;
      sheet.height = row.horizontal ? 360 : 900;
      var sections = [];
      for (var i = 0; i < 30; i++) sections.push({ title: "Section " + i, shortcuts: [
        { keys: "Ctrl + PageDown", action: i % 3 === 0 ? "Short action" :
          "A long shortcut description that must wrap across several lines in the rail. ".repeat(i % 3 + 1) }
      ] });
      root.service.publishCurrent(JSON.stringify({ layers: [{ app: { key: "app:test" }, sections: sections }] }), windowA, "");
      var viewport = findChild(sheet, row.horizontal ? "shortcutBlocks" : "shortcutList");
      expect(viewport !== null, "real scroll viewport found");
      until(function() { return viewport.contentHeight > viewport.height && viewport.height > 0; }, function() {
        return "content exceeds viewport: " + row.tag + " sections=" + sheet.sections.length + " h=" + viewport.height + " content=" + viewport.contentHeight;
      });
      wait(30);
      sheet.pageDown(); expect(viewport.contentY > 0, "page down moves content: " + row.tag + " height=" + viewport.height + " content=" + viewport.contentHeight);
      for (i = 0; i < 100; i++) sheet.pageDown();
      expect(viewport.contentY <= viewport.originY + viewport.contentHeight - viewport.height + 1, "paging clamps at end");
      for (i = 0; i < 100; i++) sheet.pageUp();
      eq(viewport.contentY, viewport.originY, "paging clamps at start");
    }
    function test_panel_docking_controls() {
      panel = createTemporaryObject(Qt.createComponent("file:" + Quickshell.env("CHEATSHEET_TEST_PLUGIN_ROOT") + "/Panel.qml"), scene);
      panel.open('{"edge":"right"}');
      eq(panel.edge, "right", "opens right");
      panel.cycleEdge(); eq(panel.edge, "top", "cycles top");
      panel.cycleEdge(); eq(panel.edge, "bottom", "cycles bottom");
      panel.cycleEdge(); eq(panel.edge, "right", "cycles right");
      expect(panel.opened, "docking preserves open state");
      eq(JSON.parse(panel.status()).edge, "right", "IPC diagnostics report the current edge");
    }
    function test_real_side_panel_host_lifecycle() {
      host = createTemporaryObject(hostComponent, scene);
      expect(host !== null, "real side-panel host created");
      var page = { title: "Shortcuts", items: [{ id: "ntw.cheatsheet", label: "Shortcuts", icon: "" }] };
      host.sidePanelState = { version: 1, pages: [page], currentPage: 0 };
      host.settings = { edge: "left", layoutMode: "overlay", pages: [page] };
      var before = calls("current");
      host.open();
      until(function() { return host.activePanels.length === 1 && root.service.clients.length === 2; }, function() {
        return "host loaded real page: panels=" + host.activePanels.length + " clients=" + root.service.clients.length + " errors=" + JSON.stringify(host.panelErrors) + " url=" + host.panelSource({ id: "ntw.cheatsheet" });
      });
      eq(calls("current"), before, "embedded host shares standalone helper");
      expect(Object.keys(host.panelErrors).length === 0, "page initialization succeeded");
      sheet.active = false;
      expect(root.service.active, "embedded page keeps service active");
      host.close();
      until(function() { return !root.service.active; }, "host deactivated page");
      host.open();
      until(function() { return root.service.active && !root.service.loading; }, "host reopened page");
      host.destroy(); host = null;
      until(function() { return !root.service.active; }, "host destruction releases page");
    }
    onCompletedChanged: if (completed) {
      console.log(qtest_results.failCount ? "RUNTIME_TESTS_FAILED" : "RUNTIME_TESTS_PASSED", qtest_results.passCount);
      Qt.exit(qtest_results.failCount ? 1 : 0);
    }
  }
  Timer { interval: 100; running: true; onTriggered: root.testsReady = true }
  Timer { interval: 55000; running: true; onTriggered: { console.error("RUNTIME_FAILURE: suite deadline"); Qt.exit(2); } }
}
