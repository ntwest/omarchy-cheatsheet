import QtQuick
import QtTest
import "../../TabMemory.js" as TabMemory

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
}
