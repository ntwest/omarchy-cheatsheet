import QtQuick
import QtTest
import "../.."

TestCase {
  name: "KeyCombo"
  when: windowShown
  width: 400
  height: 200

  Component {
    id: comboComponent
    KeyCombo {
      fontSize: 10
      symbolSize: 12
      returnSize: 14
    }
  }

  function test_chords_fit_their_measured_width_data() {
    return [
      { tag: "period and comma", text: "⌥\u202f(./,)" },
      { tag: "commas and periods with modifiers", text: "⌃\u202f⇧\u202f(./,)" },
      { tag: "bracket alternatives", text: "⌥\u202f([/])" },
      { tag: "prefix release", text: "⌃\u202fSpace then Q" },
      { tag: "prefix followed by comma key", text: "⌃\u202fSpace then ," }
    ];
  }

  function test_chords_fit_their_measured_width(data) {
    var combo = createTemporaryObject(comboComponent, this, { text: data.text });
    verify(combo !== null);
    tryVerify(function() { return combo.contentHeight > 0; });
    var count = 0;
    for (var i = 0; i < combo.children[0].children.length; i++) {
      var cap = combo.children[0].children[i];
      if (cap.modelData !== undefined && !cap.modelData.gap) {
        count++;
        compare(cap.y, 0, "A key should not wrap when the chord has its full measured width: " + cap.modelData.label);
        verify(cap.x + cap.width <= combo.width + 0.01);
        compare(cap.children[1].lineCount, 1, "A key label should stay on one line");
        verify(cap.children[1].paintedWidth <= cap.width - (cap.modelData.separator ? 0 : 2) + 0.01);
      }
    }
    verify(count >= 3);
  }
}
