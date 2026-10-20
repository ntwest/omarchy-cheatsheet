import QtQuick
import QtTest
import "../.."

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
    var component = Qt.createComponent(Qt.resolvedUrl("../../KeyLegend.qml"));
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
}
