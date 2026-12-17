import QtQuick
import QtTest
import "../../lib/TabMemory.js" as TabMemory

TestCase {
  name: "TabMemory"

  QtObject { id: firstWindow; property string title: "First terminal" }
  QtObject { id: secondWindow; property string title: "Second terminal" }

  function init() {
    TabMemory.prune([]);
  }

  function test_native_window_identity_and_panes_are_independent() {
    TabMemory.remember(firstWindow, "pane-A", "tui:herdr");
    TabMemory.remember(firstWindow, "pane-B", "desktop");
    TabMemory.remember(secondWindow, "pane-A", "app:foot");
    firstWindow.title = "Changed title";
    compare(TabMemory.recall(firstWindow, "pane-A"), "tui:herdr");
    compare(TabMemory.recall(firstWindow, "pane-B"), "desktop");
    compare(TabMemory.recall(secondWindow, "pane-A"), "app:foot");
    compare(TabMemory.recall(secondWindow, "pane-B"), "");
  }

  function test_closed_windows_are_removed_from_memory() {
    TabMemory.remember(firstWindow, "", "desktop");
    TabMemory.remember(secondWindow, "", "app:brave");
    TabMemory.prune([secondWindow]);
    compare(TabMemory.recall(firstWindow, ""), "");
    compare(TabMemory.recall(secondWindow, ""), "app:brave");
  }

  function test_keep_selected_tab_preserves_shared_and_global_tabs() {
    var footTabs = ["tui:nvim", "tui:herdr", "app:foot", "desktop", "window", "apps", "system"];
    // Global tab stays selected across app changes.
    compare(TabMemory.resolveTabIndex(footTabs, "desktop", "", 0, true), 3);
    compare(TabMemory.resolveTabIndex(footTabs, "system", "", 0, true), 6);
    // Shared layer (herdr or foot, even in a separate foot window) stays selected.
    compare(TabMemory.resolveTabIndex(footTabs, "tui:herdr", "", 0, true), 1);
    compare(TabMemory.resolveTabIndex(footTabs, "app:foot", "", 0, true), 2);
    // Unrelated previous app falls back to remembered or default tab.
    compare(TabMemory.resolveTabIndex(footTabs, "app:google-chrome", "", 0, true), 0);
    compare(TabMemory.resolveTabIndex(footTabs, "app:google-chrome", "window", 0, true), 4);
    // When disabled, always follows remembered or default tab.
    compare(TabMemory.resolveTabIndex(footTabs, "desktop", "", 0, false), 0);
    compare(TabMemory.resolveTabIndex(footTabs, "app:foot", "tui:herdr", 0, false), 1);
  }
}
