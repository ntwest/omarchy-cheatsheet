import QtQuick
import QtTest
import "../../ui"

TestCase {
  name: "KeyLegendCharacterization"

  KeyLegend {
    id: legend
    boundRightModifiers: ({ ctrl: true, altgr: true })
    boundRightModifierActions: ({ ctrl: "  Open menu  ", altgr: "  " })
  }

  function test_reserved_modifier_tooltips() {
    var entries = legend.children[0].children.filter(function(row) { return row.modelData !== undefined; });
    compare(entries.slice(0, 4).map(function(row) { return row.modelData.name; }), ["L-Ctrl", "R-Ctrl", "Alt", "AltGr"]);
    compare(entries[1].modelData.tooltip, "Right Ctrl is bound directly to Open menu. Use Left Ctrl for regular Ctrl shortcuts.");
    compare(entries[3].modelData.tooltip, "AltGr (ISO Level 3 Shift) is bound directly and is separate from Alt.");
  }
}
