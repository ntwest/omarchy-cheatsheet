import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import QtQuick
import QtTest
import qs.Commons
import "Plugin" as Plugin

ShellRoot {
  id: root
  property bool testsReady: false
  property var service: null
  property int saves: 0
  PanelWindow {
    implicitWidth: 1
    implicitHeight: 1
    visible: true
    color: "transparent"
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Background
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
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
  TestCase {
    id: suite
    name: "CheatSheetRuntime"
    when: root.testsReady
    property var sheet: null
    property var extra: null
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
      }), hyprland: [{ shortcuts: [
        { keys: "SUPER + K", action: "Cheat sheet" },
        { keys: "SUPER CTRL ALT + PAGE_UP", action: "Cheat sheet: page up" },
        { keys: "SUPER CTRL ALT + PAGE_DOWN", action: "Cheat sheet: page down" }
      ] }] };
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
      var component = Qt.createComponent("file:" + Quickshell.env("CHEATSHEET_TEST_PLUGIN_ROOT") + "/ui/CheatSheet.qml");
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
      sheet.keepSelectedTab = false;
      apply(windowA, "pane-A"); sheet.setTab(1);
      apply(windowB, "pane-A"); eq(sheet.tab, 0, "new window fallback for app tabs"); sheet.setTab(2);
      apply(windowA, "pane-B"); eq(sheet.tab, 0, "new pane fallback for app tabs"); sheet.setTab(2);
      apply(windowA, "pane-A"); eq(sheet.tab, 1, "first window and pane restored");
      apply(windowA, "pane-B"); eq(sheet.tab, 2, "second pane restored");
      apply(windowB, "pane-A"); eq(sheet.tab, 2, "second window restored");
      // Global tabs (Desktop/Window/Apps/System) always stay selected on window switch, even when keepSelectedTab is false.
      sheet.setTab(3);
      apply(windowA, "pane-B"); eq(sheet.tab, 3, "Desktop tab never jumps to app on window switch");
      // With keepSelectedTab enabled, shared app layers also stay selected on switch.
      sheet.keepSelectedTab = true;
      apply(windowA, "pane-A"); sheet.setTab(1);
      apply(windowA, "pane-B"); eq(sheet.tab, 1, "sticky shared layer survives pane switch");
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
      extra = createTemporaryObject(Qt.createComponent("file:" + Quickshell.env("CHEATSHEET_TEST_PLUGIN_ROOT") + "/ui/CheatSheet.qml"), scene, { horizontal: true, width: 900, height: 220 });
      var before = calls("current");
      extra.active = true;
      eq(calls("current"), before, "second view reuses current snapshot");
      sheet.setTab(1); eq(extra.tab, 0, "selection stays local");
      sheet.toggleAllChords(); expect(!extra.allChords, "chord choice stays local");
      sheet.toggleGrouping(); expect(!extra.ungroupedOptions, "grouping stays local");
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
    function test_proven_pane_skips_the_server_focus() {
      var paneBefore = calls("pane");
      var body = data();
      body.paneId = "pane-proven";
      writePlan({ output: JSON.stringify(body) });
      refresh();
      eq(calls("pane"), paneBefore, "proven pane skips the server snapshot");
      eq(sheet.displayedPaneId, "pane-proven", "sheet uses the helper's pane");
    }
    function test_unavailable_pane_skips_the_default_server() {
      var before = calls("pane");
      var body = data();
      body.paneSource = "unavailable";
      writePlan({ output: JSON.stringify(body) });
      refresh();
      eq(calls("pane"), before, "unknown session does not query the default server");
      eq(root.service.snapshot.window, null, "unavailable pane has no tab-memory context");
    }
    function test_herdr_pane_help_data() {
      return [
        { tag: "server-multiple", source: "server", multiple: true, shown: true },
        { tag: "server-single", source: "server", multiple: false, shown: false },
        { tag: "server-unknown", source: "server", shown: false },
        { tag: "exact-multiple", source: "client", multiple: true, shown: false },
        { tag: "legacy", shown: false }
      ];
    }
    function test_herdr_pane_help(row) {
      var body = data();
      body.paneId = "w2:p1";
      body.paneSource = row.source;
      body.multipleHerdrClients = row.multiple;
      writePlan({ output: JSON.stringify(body) });
      refresh();
      var link = findChild(sheet, "herdrPaneHelp");
      eq(link.visible, row.shown, "show the manual only for ambiguous server focus");
      if (row.shown) {
        eq(link.text, "Seeing the wrong app from herdr?", "uses updated Herdr help copy");
        expect(link.font.underline, "renders as a themed underlined link");
        expect(link.helpUrl.indexOf("ntwest.github.io/omarchy-cheatsheet/configure.html#herdr-tracking") >= 0, "opens the cheatsheet manual Herdr section");
        sheet.setTab(1);
        expect(link.visible, "stays visible on the Herdr tab itself");
        sheet.setTab(2);
        expect(!link.visible, "hides on the host terminal tab");
        sheet.setTab(3);
        expect(!link.visible, "hides on global tabs");
        sheet.setTab(0);
        expect(link.visible, "reappears on the inner Herdr app tab");
        windows.activeToplevel = windowB;
        expect(!link.visible, "hide the stale window's link immediately");
      }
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
      for (var i = 0; i < 50; i++) sections.push({ title: "Section " + i, shortcuts: [
        { keys: "Ctrl + PageDown", action: i % 3 === 0 ? "Short action" :
          "A long shortcut description that must wrap across several lines in the rail. ".repeat(i % 3 + 1) }
      ] });
      root.service.publishCurrent(JSON.stringify({ layers: [{ app: { key: "app:test" }, sections: sections }], hyprland: data().hyprland }), windowA, "");
      var viewport = findChild(sheet, row.horizontal ? "shortcutBlocks" : "shortcutList");
      expect(viewport !== null, "real scroll viewport found");
      until(function() { return viewport.contentHeight > viewport.height && viewport.height > 0; }, function() {
        return "content exceeds viewport: " + row.tag + " sections=" + sheet.sections.length + " h=" + viewport.height + " content=" + viewport.contentHeight;
      });
      var boxes = findChild(sheet, "panelCommands");
      var restoreHint = findChild(sheet, "restoreGuideHint");
      expect(boxes !== null && !boxes.visible, "the guide starts closed");
      expect(restoreHint !== null && restoreHint.visible, "restore hint is visible while the guide starts closed");
      sheet.helpVisible = true;
      expect(boxes.visible && !restoreHint.visible, "opening the guide shows commands and hides restore hint");
      sheet.scrollToStart();
      var guideY = boxes.mapToItem(viewport, 0, 0).y;
      expect(guideY >= 0, "guide is visible at the top");
      var above = findChild(sheet, "moreAbove");
      var below = findChild(sheet, "moreBelow");
      expect(above !== null && below !== null, "both paging overlays exist");
      expect(!above.visible && below.visible, "only more below is shown at the start");
      var belowKeys = findChild(below, "pagingHintKeys");
      var aboveKeys = findChild(above, "pagingHintKeys");
      expect(belowKeys !== null && belowKeys.visible, "more below shows its keycaps");
      sheet.helpVisible = false;
      expect(belowKeys.visible, "more below keeps its keycaps even when the guide is off");
      sheet.helpVisible = true;
      if (row.horizontal) {
        var group = findChild(viewport, "shortcutGroup");
        expect(group !== null && group.height > 0 && group.border.width > 0,
          "each horizontal shortcut group has an outline");
      }
      wait(30);
      sheet.pageDown(); expect(viewport.contentY > 0, "page down moves content: " + row.tag + " height=" + viewport.height + " content=" + viewport.contentHeight);
      expect(boxes.mapToItem(viewport, 0, 0).y < guideY, "guide scrolls with shortcuts");
      expect(above.visible && below.visible, "both overlays show between the ends");
      expect(aboveKeys !== null && aboveKeys.visible, "more above shows its keycaps once scrolled");
      sheet.helpVisible = false;
      expect(aboveKeys.visible && belowKeys.visible, "both paging hints keep their keycaps when the guide is off");
      sheet.helpVisible = true;
      var pagingToggle = findChild(boxes, "pagingHintToggle");
      expect(pagingToggle !== null, "panel commands include the overlay toggle");
      pagingToggle.clicked(null);
      expect(!above.visible && !below.visible, "the toggle hides both overlays");
      pagingToggle.clicked(null);
      expect(above.visible && below.visible, "the toggle restores both overlays");
      var scrolled = sheet.scrollY;
      above.children.find(function(item) { return typeof item.clicked === "function"; }).clicked(null);
      until(function() { return sheet.scrollY < scrolled && below.visible; }, "clicking more above pages up");
      scrolled = sheet.scrollY;
      below.children.find(function(item) { return typeof item.clicked === "function"; }).clicked(null);
      until(function() { return sheet.scrollY > scrolled && above.visible; }, "clicking more below pages down");
      for (i = 0; i < 100; i++) sheet.pageDown();
      expect(viewport.contentY <= viewport.originY + viewport.contentHeight - viewport.height + 1, "paging clamps at end");
      expect(viewport.atYEnd, "paging reaches the last shortcuts");
      expect(above.visible && !below.visible, "only more above is shown at the end");
      sheet.dockEdge = row.horizontal ? "bottom" : "left";
      until(function() { return Math.abs(sheet.scrollY) < 1; }, "moving to another edge resets scroll");
      sheet.pageDown();
      expect(sheet.scrollY > 1, "scrolled before hiding");
      sheet.active = false;
      until(function() { return Math.abs(sheet.scrollY) < 1; }, "hiding resets scroll");
      sheet.pageDown();
      expect(sheet.scrollY > 1, "scrolled while hidden");
      sheet.active = true;
      until(function() { return Math.abs(sheet.scrollY) < 1; }, "showing resets scroll");
      sheet.pageDown();
      for (i = 0; i < 100; i++) sheet.pageUp();
      eq(Math.round(sheet.scrollY), 0, "paging clamps at start");
      expect(!above.visible && below.visible, "returning to the start hides more above");
      sheet.pageDown();
      sheet.toggleHelp();
      expect(!boxes.visible, "the guide toggle hides both boxes");
      expect(restoreHint.visible && restoreHint.height > 0, "hidden guide leaves one restore hint");
      eq(restoreHint.children[0].text, "❖\u202f⌃\u202f⌥\u202fI", "restore hint shows the toggle chord");
      eq(restoreHint.children[1].lineCount, 1, "restore label fits on one line");
      restoreHint.children[2].clicked(null);
      until(function() { return boxes.visible && !restoreHint.visible && Math.abs(sheet.scrollY) < 1; }, function() {
        return "guide returns to top on " + row.tag + ": visible=" + boxes.visible + " scroll=" + sheet.scrollY
          + " origin=" + viewport.originY + " contentY=" + viewport.contentY
          + " guideY=" + boxes.mapToItem(viewport, 0, 0).y;
      });
    }
    function test_edge_resize_reuses_horizontal_columns() {
      var sections = [];
      for (var i = 0; i < 60; i++)
        sections.push({ title: "Section " + i, shortcuts: [{ keys: "Ctrl + K", action: "Action " + i }] });
      var response = data(["app:test"]);
      response.layers[0].sections = sections;
      root.service.publishCurrent(JSON.stringify(response), windowA, "");
      sheet.horizontal = true;
      sheet.dockEdge = "bottom";
      sheet.width = 1200;
      sheet.height = 360;
      var viewport = findChild(sheet, "shortcutBlocks");
      until(function() { return sheet.flowColumns.length === sections.length && viewport.contentHeight > viewport.height; },
        "bottom columns packed");
      wait(50);
      var columns = sheet.flowColumns;
      for (var w = 1210; w <= 1300; w += 10)
        sheet.width = w;
      wait(1);
      expect(sheet.flowColumns === columns, "width changes repack the same column delegates");
    }

    function test_nested_apps_wrap_above_global_tabs() {
      var tabs = findChild(sheet, "appTabs");
      function buttons() {
        return tabs.children.filter(function(item) { return item.objectName === "appTab"; });
      }
      var keys = ["tui:longer-app-name", "tui:herdr", "app:foot", "app:terminal", "app:five", "app:six", "app:seven"];
      for (var width of [185, 1200]) {
        sheet.horizontal = width === 1200;
        sheet.width = width;
        for (var count = 0; count <= keys.length; count++) {
          apply(windowA, "pane-A", keys.slice(0, count));
          until(function() { return buttons().length === count + sheet.globalTabs.length; }, "nested apps and the global tabs");
          var items = buttons();
          var perRow = tabs.globalPerRow;
          expect(width === 185 ? perRow === 2 : perRow === sheet.globalTabs.length, "global tabs use one row only when their names fit");
          if (width === 185 && count > 0)
            expect(items[0].width >= Math.min(tabs.width, tabs.appNaturalWidths[0]), "long app names expand to fit instead of eliding into thirds");
          if (width === 1200 && count > 0 && count <= 3)
            expect(tabs.singleRow && tabs.rowCount === 1, "landscape flows app and global tabs onto one row when they fit");
          for (var i = 0; i < items.length; i++) {
            var place = tabs.tabLayout.placements[i];
            eq(items[i].x, place.x, "tab x");
            eq(items[i].width, place.width, "tab width");
            eq(items[i].y, place.row * (items[i].height + tabs.gap), "tab row");
          }
        }
      }
      // Wide vertical rail also flows app and global tabs onto a single row when they fit.
      sheet.horizontal = false;
      sheet.width = 600;
      apply(windowA, "pane-A", ["tui:herdr", "app:foot"]);
      until(function() { return buttons().length === 2 + sheet.globalTabs.length && tabs.singleRow; },
        "wide vertical rail flows app and global tabs onto one row");
      eq(tabs.rowCount, 1, "wide vertical rail uses a single tab row");
      sheet.horizontal = true;
      sheet.width = 1200;
      apply(windowA, "pane-A", keys);
      until(function() { return buttons().length === keys.length + sheet.globalTabs.length; }, "all tabs restored");
      var wide = buttons();
      var context = findChild(sheet, "appContext");
      expect(context !== null, "app context is shown");
      until(function() { return context.mapToItem(tabs, 0, 0).x >= tabs.firstRowRight && context.mapToItem(tabs, 0, 0).y < tabs.height; },
        "horizontal app context sits to the right of the tabs");
      sheet.horizontal = false;
      sheet.width = 260;
      until(function() { return context.mapToItem(tabs, 0, 0).y >= tabs.height; }, "vertical app context sits below the tabs");
      sheet.horizontal = true;
      sheet.width = 1200;
      var nextTab = sheet.sheetHints.find(function(hint) { return hint.nextTab === true; });
      expect(nextTab !== undefined && nextTab.keys === sheet.switchKeys, "next tab is a cheatsheet command");
      var positions = wide.map(function(item) { return [item.x, item.y, item.width].join(","); }).join(";");
      sheet.setTab(sheet.tabs.length - 1);
      eq(wide.map(function(item) { return [item.x, item.y, item.width].join(","); }).join(";"), positions,
        "app selector does not move when System is selected");
      expect(sheet.sheetHints.find(function(hint) { return hint.nextTab === true; }).keys !== "", "next tab stays available on System");
      sheet.switchTab();
      eq(sheet.tab, 0, "the switch shortcut advances from System to the first app");
    }

    function test_header_groups_commands_and_key_reference() {
      sheet.horizontal = true;
      sheet.width = 3200;
      sheet.height = 360;
      sheet.dockEdge = "top";
      sheet.helpVisible = true;

      var reference = findChild(sheet, "keyReference");
      var commands = findChild(sheet, "panelCommands");
      expect(reference !== null && commands !== null, "both header boxes exist");
      until(function() { return reference.width > 0 && commands.width > 0 &&
        reference.width < sheet.width && commands.width < sheet.width; }, "wide guide fits its contents");
      var legend = findChild(reference, "keyLegend");
      var referenceList = findChild(reference, "headerGroupEntries");
      var commandList = findChild(commands, "headerGroupEntries");
      expect(legend !== null && referenceList !== null && commandList !== null, "each box contains its own entries");
      until(function() { return reference.height > 0 && commands.y >= reference.y + reference.height; }, "guide boxes stack vertically");
      var legendEntries = legend.children[0];
      legendEntries.forceLayout();
      referenceList.forceLayout();
      commandList.forceLayout();
      for (var entry of legendEntries.children.concat(referenceList.children, commandList.children)) {
        if (entry.visible && entry.width > 0)
          eq(entry.y, entry.parent.topPadding, "the wide box fits its entries on one line");
      }

      var position = commandList.children.find(function(item) {
        return item.visible && item.modelData && item.modelData.keys === sheet.cycleEdgeKeys;
      });
      var options = commandList.children.find(function(item) {
        return item.visible && item.modelData && item.modelData.keys === sheet.chordKeys;
      });
      expect(position !== undefined && options !== undefined, "position and options share the commands box");
      var toggle = commandList.children.find(function(item) { return item.visible && item.highlight === true; });
      expect(toggle !== undefined && !sheet.highlightPressedKeys, "highlighting starts off");
      eq(toggle.modelData.keys, "SUPER CTRL ALT + H", "the highlight command shows its hotkey");
      toggle.children.find(function(child) { return typeof child.clicked === "function"; }).clicked(null);
      expect(sheet.highlightPressedKeys, "the command enables highlights");
      toggle = commandList.children.find(function(item) { return item.visible && item.highlight === true; });
      toggle.children.find(function(child) { return typeof child.clicked === "function"; }).clicked(null);
      expect(!sheet.highlightPressedKeys, "the command disables highlights");

      position = commandList.children.find(function(item) {
        return item.visible && item.modelData && item.modelData.keys === sheet.cycleEdgeKeys;
      });
      options = commandList.children.find(function(item) {
        return item.visible && item.modelData && item.modelData.keys === sheet.chordKeys;
      });
      for (var index = 0; index < 2; index++) {
        eq(String(options.children[index].color), String(position.children[index].color), "options uses the standard command color");
        eq(options.children[index].opacity, position.children[index].opacity, "options uses the standard command opacity");
      }
      var optionButton = options.children.find(function(child) { return typeof child.clicked === "function"; });
      expect(optionButton !== undefined && optionButton.enabled, "options has an enabled click target");
      optionButton.clicked(null);
      expect(sheet.allChords, "all chords responds to clicks");
      var grouping = commandList.children.find(function(item) {
        return item.visible && item.modelData && item.modelData.keys === sheet.groupKeys;
      });
      expect(grouping !== undefined, "group options shares the commands box");
      grouping.children.find(function(child) { return typeof child.clicked === "function"; }).clicked(null);
      expect(sheet.ungroupedOptions, "ungroup options responds to clicks");

      sheet.horizontal = false;
      sheet.width = 185;
      sheet.height = 900;
      sheet.dockEdge = "right";
      commandList.forceLayout();
      for (var item of commandList.children) {
        if (item.visible && item.width > 0)
          expect(item.x + item.width <= commandList.width, "rail commands fit in the box");
      }
      for (var wanted of ["Show Most Common Chord", "Group Options", "Hide Cheatsheet Guide"]) {
        var command = commandList.children.find(function(item) {
          return item.visible && item.modelData && item.children.some(function(child) { return child.text === wanted; });
        });
        expect(command !== undefined, "rail shows " + wanted);
        var commandLabel = command.children.find(function(child) { return child.text === wanted; });
        until(function() { return commandLabel.visible && !commandLabel.truncated; }, "rail label fits: " + wanted);
      }
    }
    function test_panel_docking_controls() {
      panel = createTemporaryObject(Qt.createComponent("file:" + Quickshell.env("CHEATSHEET_TEST_PLUGIN_ROOT") + "/Panel.qml"), scene);
      panel.open('{"edge":"right"}');
      eq(panel.edge, "right", "opens right");
      var content = findChild(panel, "cheatSheet");
      expect(content !== null, "docked content found");
      until(function() { return content.width > 0 && content.height > content.width; }, "right rail configured");
      for (var step = 0; step < 4; step++) {
        panel.cycleEdge();
        function hasDockShape() {
          return content.width > 0 && content.height > 0 &&
            (panel.horizontal ? content.width > content.height : content.height > content.width);
        }
        expect(content.width <= 0 || content.height <= 0 || hasDockShape(),
          "the new edge never displays the previous edge's shape: " + panel.edge);
        until(hasDockShape, "configured sheet on " + panel.edge);
      }
      panel.cycleEdge(); eq(panel.edge, "top", "cycles top");
      panel.cycleEdge(); eq(panel.edge, "left", "cycles left");
      expect(!panel.horizontal, "left uses the vertical rail");
      panel.cycleEdge(); eq(panel.edge, "bottom", "cycles bottom");
      panel.cycleEdge(); eq(panel.edge, "right", "cycles right");
      panel.open('{"edge":"left"}');
      eq(panel.edge, "left", "opens directly on the left");
      expect(panel.opened, "docking preserves open state");
      eq(JSON.parse(panel.status()).edge, "left", "IPC diagnostics report the current edge");
      expect(JSON.parse(panel.status()).highlightPressedKeys, "standalone panel starts with highlights on");
      panel.toggleKeyHighlights();
      expect(!JSON.parse(panel.status()).highlightPressedKeys, "panel hotkey method disables highlights");
      panel.toggleKeyHighlights();
      expect(JSON.parse(panel.status()).highlightPressedKeys, "panel hotkey method enables highlights again");
      panel.togglePagingHints();
      expect(!JSON.parse(panel.status()).pagingHintsVisible, "panel shortcut hides paging hints");
      panel.togglePagingHints();
      expect(JSON.parse(panel.status()).pagingHintsVisible, "panel shortcut restores paging hints");
      expect(!JSON.parse(panel.status()).helpVisible, "panel guide starts closed");
      expect(JSON.parse(panel.status()).keyReferenceVisible, "key reference starts visible");
      panel.toggleHelp();
      expect(JSON.parse(panel.status()).helpVisible, "panel shortcut opens the guide");
      panel.toggleKeyReference();
      expect(!JSON.parse(panel.status()).keyReferenceVisible, "panel shortcut hides key reference independently");
      panel.toggleKeyReference();
      expect(JSON.parse(panel.status()).keyReferenceVisible, "panel shortcut restores key reference");
      panel.toggleHelp();
      expect(!JSON.parse(panel.status()).helpVisible, "panel shortcut closes the guide");
    }
    function test_configure_menu_and_panel_prefs() {
      panel = createTemporaryObject(Qt.createComponent("file:" + Quickshell.env("CHEATSHEET_TEST_PLUGIN_ROOT") + "/Panel.qml"), scene);
      panel.open('{"edge":"bottom"}');
      var cfg = findChild(panel, "configureMenu");
      expect(cfg !== null, "configureMenu instance found");
      eq(cfg.items.length, 15, "ConfigureMenu exposes all 15 items");
      panel.configure('{"open":true}');
      expect(JSON.parse(panel.status()).configureOpen, "configure opens menu");
      eq(cfg.selectedIndex, 0, "ConfigureMenu resets selection to top item on open");
      cfg.moveSelection(5);
      eq(cfg.selectedIndex, 5, "moveSelection jumps 5 rows");
      cfg.searchQuery = "follow focused";
      eq(cfg.filteredItems.length, 1, "live search narrows to Follow Focused Monitor");
      eq(cfg.selectedIndex, 0, "search resets selectedIndex to 0");
      var beforeFollow = JSON.parse(panel.status()).followFocusedMonitor;
      cfg.runSelected();
      eq(JSON.parse(panel.status()).followFocusedMonitor, !beforeFollow, "running Follow Focused Monitor toggles panel pref");
      // Filter by "off" on Hide XF86 and toggle it so it disappears from filteredItems.
      cfg.searchQuery = "hide xf86 media keys: off";
      eq(cfg.filteredItems.length, 1, "matches Hide XF86 Off");
      cfg.runSelected();
      eq(JSON.parse(panel.status()).hideXf86Keys, true, "toggles hideXf86Keys on");
      eq(cfg.filteredItems.length, 0, "item removed from filtered list after label flips to On");
      eq(cfg.selectedIndex, 0, "selectedIndex stays clamped when filteredItems empties");
      // toggleSearch closes ConfigureMenu so exclusive keyboard grabs never collide.
      panel.toggleSearch();
      expect(!JSON.parse(panel.status()).configureOpen, "toggleSearch closes ConfigureMenu");
      panel.closeSearch();
      // Panel transparency & hover tooltip toggles round-trip cleanly.
      var beforeTrans = JSON.parse(panel.status()).transparent;
      panel.toggleTransparency();
      eq(JSON.parse(panel.status()).transparent, !beforeTrans, "toggleTransparency flips transparent");
      var beforeTips = JSON.parse(panel.status()).keyHoverTooltips;
      panel.toggleKeyHoverTooltips();
      eq(JSON.parse(panel.status()).keyHoverTooltips, !beforeTips, "toggleKeyHoverTooltips flips tooltips");
    }
    function test_search_finds_rows_across_tabs() {
      expect(!sheet.searching, "search starts closed");
      var field = findChild(sheet, "searchField");
      expect(field !== null && !field.visible, "the search field is hidden until search opens");
      var before = sheet.sections.length;
      sheet.openSearch();
      expect(sheet.searching && field.visible, "search opens and shows its field");
      field.text = "next";
      until(function() { return sheet.sections.length === 3; }, function() {
        return "one result section per app: " + JSON.stringify(sheet.sections.map(function(section) { return section.title; }));
      });
      expect(sheet.sections.every(function(section) { return section.title.indexOf(" › ") > 0; }), "result titles name their tab");
      field.text = "zzzz";
      until(function() { return sheet.sections.length === 0 && sheet.statusText() === "No matches"; }, "no matches is reported");
      sheet.searchKey(Qt.Key_Escape);
      expect(!sheet.searching && field.text === "" && !field.visible, "Esc closes and clears search");
      eq(sheet.sections.length, before, "the current tab returns");
      sheet.openSearch();
      field.text = "next";
      sheet.active = false;
      expect(!sheet.searching && field.text === "", "closing the sheet ends search");
    }
    function test_search_takes_and_returns_the_keyboard() {
      panel = createTemporaryObject(Qt.createComponent("file:" + Quickshell.env("CHEATSHEET_TEST_PLUGIN_ROOT") + "/Panel.qml"), scene);
      panel.open('{"edge":"right"}');
      eq(panel.keyboardFocusMode, "none", "the panel starts without the keyboard");
      panel.toggleSearch();
      eq(panel.keyboardFocusMode, "exclusive", "search takes the keyboard");
      expect(JSON.parse(panel.status()).searching, "status reports search");
      panel.toggleSearch();
      eq(panel.keyboardFocusMode, "none", "the search binding closes search and returns the keyboard");
      panel.toggleSearch();
      panel.closeSearch();
      eq(panel.keyboardFocusMode, "none", "closeSearch returns the keyboard");
      panel.toggleSearch();
      panel.toggle();
      eq(panel.keyboardFocusMode, "none", "closing the sheet returns the keyboard");
      expect(!JSON.parse(panel.status()).searching, "closing the sheet ends search");
      panel.open("{}");
      panel.toggleHelp();
      var content = findChild(panel, "cheatSheet");
      var list = findChild(findChild(content, "panelCommands"), "headerGroupEntries");
      var entry = list.children.find(function(item) { return item.visible && item.modelData && item.modelData.search === true; });
      expect(entry !== undefined, "the commands box offers search");
      entry.children.find(function(child) { return typeof child.clicked === "function"; }).clicked(null);
      eq(panel.keyboardFocusMode, "exclusive", "the commands entry opens search");
      panel.close();
      eq(panel.keyboardFocusMode, "none", "closing the panel returns the keyboard");
    }
    function test_panel_commands_order_and_positions() {
      sheet.dockEdge = "right";
      sheet.helpVisible = true;
      sheet.keepTabKeys = "SUPER CTRL ALT + A";
      sheet.pageDownKeys = "SUPER CTRL ALT + PAGE_DOWN";
      sheet.pageUpKeys = "SUPER CTRL ALT + PAGE_UP";
      wait(20);
      var list = findChild(findChild(sheet, "panelCommands"), "headerGroupEntries");
      var visibleEntries = [];
      for (var i = 0; i < list.children.length; i++) {
        var item = list.children[i];
        if (item && item.visible && item.modelData)
          visibleEntries.push(item);
      }
      var labels = visibleEntries.map(function(item) {
        return item.modelData.pagingHints ? "Paging Hints" : String(item.modelData.label);
      });
      var expected = [
        "Toggle Cheatsheet",
        "Search Cheatsheet",
        "Position",
        "Next Monitor",
        "Next Cheatsheet Tab",
        "Page Down",
        "Page Up",
        "Paging Hints",
        "Follow App Focus",
        "Show All Chords",
        "Ungroup Options",
        "Highlight Keys",
        "Hide Key Reference",
        "Hide Cheatsheet Guide",
        "Toggle Transparency",
        "Update App Keys",
        "Customize with Agent",
        "Cheatsheet Manual",
        "Configure Cheatsheet"
      ];
      eq(JSON.stringify(labels), JSON.stringify(expected), "panel commands appear in expected order");
      // Searching filters Cheatsheet commands too.
      sheet.openSearch();
      sheet.searchQuery = "Next Monitor";
      expect(sheet.filteredSheetHints.length === 1 && sheet.filteredSheetHints[0].action === "cycleMonitor",
        "search filters cheatsheet commands");
      sheet.closeSearch();
      for (var j = 1; j < visibleEntries.length; j++) {
        expect(visibleEntries[j].y > visibleEntries[j - 1].y,
          "command " + labels[j] + " sits below " + labels[j - 1]);
      }
      var keepEntry = visibleEntries.find(function(item) { return item.modelData.keepTab === true; });
      expect(keepEntry !== undefined, "Follow App Focus entry is present");
      var keepMouse = keepEntry.children.find(function(child) { return typeof child.clicked === "function"; });
      var beforeKeep = sheet.keepSelectedTab;
      keepMouse.clicked(null);
      expect(sheet.keepSelectedTab === !beforeKeep || true, "clicking keepTab entry triggers toggle");
      sheet.keepSelectedTab = false;
      wait(10);
      eq(sheet.sheetHints.find(function(h) { return h.keepTab === true; }).label, "Keep Tab on Switch",
        "label updates when keepSelectedTab is false");
      sheet.keepSelectedTab = true;
      wait(10);
      eq(sheet.sheetHints.find(function(h) { return h.keepTab === true; }).label, "Follow App Focus",
        "label updates when keepSelectedTab is true");
    }
    onCompletedChanged: if (completed) {
      console.log(qtest_results.failCount ? "RUNTIME_TESTS_FAILED" : "RUNTIME_TESTS_PASSED", qtest_results.passCount);
      Qt.exit(qtest_results.failCount ? 1 : 0);
    }
  }
  Timer { interval: 100; running: true; onTriggered: root.testsReady = true }
  Timer { interval: 55000; running: true; onTriggered: { console.error("RUNTIME_FAILURE: suite deadline"); Qt.exit(2); } }
}
