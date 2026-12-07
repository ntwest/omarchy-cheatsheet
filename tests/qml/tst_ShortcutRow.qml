import QtQuick
import QtTest
import "../../ui"

TestCase {
  name: "ShortcutRow"
  visible: true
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
      { tag: "rail", padding: 4 },
      { tag: "horizontal", padding: 2 }
    ];
  }

  function test_wrapping_and_changes_fit_the_row(data) {
    var row = createTemporaryObject(rowComponent, this, {
      width: 210, keyVerticalPadding: data.padding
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
    verify(Math.abs(action.y + action.height / 2 - keys.parent.y - keys.parent.height / 2) <= 1);
    verify(action.x >= keys.parent.width);
    verify(action.x + action.width <= row.width);
  }

  function test_shared_modifier_choices_have_one_outline_and_a_tall_divider() {
    for (var keys of ["Ctrl + (A/E)", "Alt + (B/F)", "Ctrl + (U/K)", "Ctrl + (R/S)"]) {
      var row = createTemporaryObject(rowComponent, this, {width: 220, keys: keys});
      var flow = findChild(row, "choiceFlow");
      tryVerify(function() { return flow.visible && flow.children.length >= 2; });
      var prefix = flow.children[0], choices = flow.children[1];
      verify(!findChild(prefix, "chordOutline").visible);
      var outline = findChild(choices, "chordOutline");
      verify(outline.visible);
      var chord = choices.children[2];
      compare(chord.x - outline.x, outline.x + outline.width - chord.x - chord.implicitWidth);
      compare(chord.y - outline.y, outline.y + outline.height - chord.y - chord.contentHeight);
      verify(chord.x - outline.x === 3 && chord.y === 0 && outline.y === -2);
      var caps = choices.children[2].children[0].children;
      var divider = caps.find(function(cap) { return cap.divider === true; });
      verify(divider !== undefined && divider.width === 3);
      var line = findChild(divider, "choiceDivider");
      verify(line.visible && line.height >= caps[0].height);
    }
  }

  function test_single_key_alternatives_only_have_keycaps() {
    for (var keys of ["j / k", "Space / PageUp"]) {
      var row = createTemporaryObject(rowComponent, this, {width: 220, keys: keys});
      var flow = findChild(row, "choiceFlow");
      verify(!findChild(flow.children[0], "chordOutline").visible);
      verify(!findChild(flow.children[1], "chordOutline").visible);
      verify(flow.children[1].children[0].visible);
    }
  }

  function test_clipboard_alternatives_wrap_as_complete_chords() {
    var row = createTemporaryObject(rowComponent, this, {
      width: 135, keys: "Ctrl + Insert / Ctrl + Shift + C", action: "Copy selection to clipboard"
    });
    var flow = findChild(row, "choiceFlow");
    var action = findChild(row, "actionLabel");
    tryVerify(function() { return row.keysWidth > 0 && row.stacked; });
    var first = flow.children[0], second = flow.children[1];
    row.width = Math.ceil(Math.max(first.implicitWidth, second.implicitWidth) + row.keyHorizontalPadding);
    tryVerify(function() { return second.y >= first.height; });
    compare(second.width, second.implicitWidth);
    compare(second.children[0].height, second.height);
    verify(action.x > 0 && action.y >= flow.height);
  }

  function test_single_line_keeps_its_height_when_the_width_changes() {
    var row = createTemporaryObject(rowComponent, this, {
      width: 180, singleLine: true, keyVerticalPadding: 2
    });
    verify(row !== null);
    var action = findChild(row, "actionLabel");
    tryVerify(function() { return action.lineCount === 1 && row.height > 0; });
    var height = row.height;
    row.width = 420;
    tryVerify(function() { return row.height === height && action.lineCount === 1; });
    row.width = 120;
    tryVerify(function() { return row.height === height && action.lineCount === 1; });
  }
}
