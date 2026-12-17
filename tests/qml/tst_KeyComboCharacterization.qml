import QtQuick
import QtTest
import "../../ui"

TestCase {
  name: "KeyComboCharacterization"

  KeyCombo { id: combo }

  function test_ranges_data() {
    return [
      { tag: "wrap to zero", label: "8-0", held: "0", pressed: true },
      { tag: "outside wrap", label: "8-0", held: "1", pressed: false },
      { tag: "ascending digit range", label: "2..4", held: "3", pressed: true },
      { tag: "descending digit range", label: "4-2", held: "3", pressed: false },
      { tag: "function range without second prefix", label: "f8–10", held: "F9", pressed: true },
      { tag: "descending function range", label: "F10-F8", held: "F9", pressed: false },
      { tag: "direct label wins", label: "F10-F8", held: "F10-F8", pressed: true }
    ];
  }

  function test_ranges(row) {
    var keys = {};
    keys[row.held] = true;
    combo.pressedKeys = keys;
    compare(combo.isTokenPressed(row.label), row.pressed);
  }

  function test_shared_prefix_is_sided_and_applies_to_each_choice() {
    combo.text = "(A/⇧B)";
    combo.sharedPrefix = "R⌃";
    combo.pressedKeys = { "⌃": true, "R⌃": true, "⇧": true };
    verify(!combo.chordModifiersMatch(0));
    verify(combo.chordModifiersMatch(combo.tokens.length - 1));
    combo.pressedKeys = { "⌃": true, "L⌃": true, "⇧": true };
    verify(!combo.chordModifiersMatch(combo.tokens.length - 1));
  }

  function test_literal_hold_and_empty_choice() {
    compare(combo.keyTokens("Hold")[0].holdTag, false);
    compare(combo.keyTokens("(A/)").map(function(token) { return token.label; }), ["A", "|"]);
  }
}
