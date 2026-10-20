import QtQuick
import QtTest
import "../.."

TestCase {
  name: "ShortcutRow"
  when: windowShown
  width: 400
  height: 400

  Component {
    id: rowComponent
    ShortcutRow {
      height: implicitHeight
      keys: "Ctrl + Alt + PageDown"
      action: "Move to the next page of shortcuts in the current application"
    }
  }

  function test_wrapping_and_changes_fit_the_row_data() {
    return [
      { tag: "rail", padding: 4, top: 2 },
      { tag: "horizontal", padding: 2, top: 0 }
    ];
  }

  function test_wrapping_and_changes_fit_the_row(data) {
    var row = createTemporaryObject(rowComponent, this, {
      width: 210, keyVerticalPadding: data.padding, actionTopMargin: data.top
    });
    verify(row !== null);
    var keys = findChild(row, "keysLabel");
    var action = findChild(row, "actionLabel");
    tryVerify(function() { return action.lineCount > 1 && row.height > 0; });
    verify(action.y + action.implicitHeight <= row.height);
    verify(keys.parent.height <= row.height);
    var narrowHeight = row.height;
    row.width = 380;
    tryVerify(function() { return row.height < narrowHeight; });
    row.keys = "Alt + ,";
    row.action = "Previous";
    compare(action.text, "Previous");
    compare(keys.text, "⌥\u202f,");
    verify(action.x >= keys.parent.width);
    verify(action.x + action.width <= row.width);
  }
}
