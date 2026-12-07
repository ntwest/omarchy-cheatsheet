import QtQuick
import QtTest
import "../../ui"

TestCase {
  name: "KeyLegend"
  when: windowShown
  width: 700
  height: 400

  KeyLegend {
    id: initialLegend
    width: 210
    fontSize: 10
  }

  function test_initial_reference_keycaps_are_visible() {
    var count = 0;
    for (var i = 0; i < initialLegend.children[0].children.length; i++) {
      var entry = initialLegend.children[0].children[i];
      if (entry.modelData !== undefined) {
        count++;
        verify(entry.children[0].width > 0, "Initial keycap width: " + entry.modelData.key);
        verify(entry.children[0].height > 0, "Initial keycap height: " + entry.modelData.key);
      }
    }
    compare(count, 8);
  }

  function test_reference_wraps_in_the_narrow_rail() {
    var component = Qt.createComponent(Qt.resolvedUrl("../../ui/KeyLegend.qml"));
    compare(component.status, Component.Ready, component.errorString());
    var legend = createTemporaryObject(component, this, { width: 210, fontSize: 10 });
    verify(legend !== null);
    tryVerify(function() { return legend.implicitHeight > 0; });
    var count = 0;
    for (var i = 0; i < legend.children[0].children.length; i++) {
      var entry = legend.children[0].children[i];
      if (entry.modelData !== undefined) {
        count++;
        verify(entry.children[0].width > 0, "Reference keycap must be visible: " + entry.modelData.key);
        verify(entry.x + entry.width <= legend.width);
      }
    }
    compare(count, 8);
    var narrowHeight = legend.implicitHeight;
    legend.width = 650;
    tryVerify(function() { return legend.implicitHeight < narrowHeight; });
  }

  function test_right_alt_bound_splits_alt_into_left_and_right_in_legend() {
    var component = Qt.createComponent(Qt.resolvedUrl("../../ui/KeyLegend.qml"));
    compare(component.status, Component.Ready, component.errorString());
    var legend = createTemporaryObject(component, this, { width: 300, fontSize: 10, rightAltBound: true });
    verify(legend !== null);
    var entries = [];
    for (var i = 0; i < legend.children[0].children.length; i++) {
      var entry = legend.children[0].children[i];
      if (entry.modelData !== undefined)
        entries.push(entry.modelData.key + ":" + entry.modelData.name);
    }
    compare(entries.length, 9);
    verify(entries.indexOf("⌥:L-Alt") >= 0);
    verify(entries.indexOf("R⌥:R-Alt") >= 0);
    var rAltRow = null;
    for (var j = 0; j < legend.children[0].children.length; j++) {
      var row = legend.children[0].children[j];
      if (row.modelData && row.modelData.key === "R⌥")
        rAltRow = row;
    }
    verify(rAltRow !== null && rAltRow.modelData.locked === true);
    var badge = findChild(rAltRow, "reservedBadge");
    verify(badge !== null);
    compare(badge.text, "\uf071");
    verify(badge.width > 0);
    verify(rAltRow.modelData.tooltip.indexOf("Right Alt is bound directly") >= 0);
  }

  function test_altgr_bound_keeps_plain_alt_and_shows_altgr_badge() {
    var component = Qt.createComponent(Qt.resolvedUrl("../../ui/KeyLegend.qml"));
    compare(component.status, Component.Ready, component.errorString());
    var legend = createTemporaryObject(component, this, {
      width: 320,
      fontSize: 10,
      boundRightModifiers: { alt: true, altgr: true },
      boundRightModifierActions: { altgr: "Dictation" }
    });
    verify(legend !== null);
    var entries = [];
    var altGrTooltip = "";
    for (var i = 0; i < legend.children[0].children.length; i++) {
      var entry = legend.children[0].children[i];
      if (entry.modelData !== undefined) {
        entries.push(entry.modelData.key + ":" + entry.modelData.name);
        if (entry.modelData.key === "⇨")
          altGrTooltip = entry.modelData.tooltip;
      }
    }
    verify(entries.indexOf("⌥:Alt") >= 0);
    verify(entries.indexOf("⇨:AltGr") >= 0);
    verify(altGrTooltip.indexOf("Dictation") >= 0);
  }
}
