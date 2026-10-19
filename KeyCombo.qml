pragma ComponentBehavior: Bound
import QtQuick

// Keep glyph placement independent of font baselines and rich-text line height.
Item {
  id: root
  property string text: ""
  property string fontFamily: "monospace"
  property color color: "white"
  property int fontSize: 12
  property int symbolSize: 14
  property int returnSize: 16
  property real returnOffset: 2
  function keyTokens(value) {
    var labels = String(value || "").match(/Pg[↑↓]|[⌃⌥⇧❖⇥⏎⌫⎋←↑↓→]|\u202f|\s+|[^\s⌃⌥⇧❖⇥⏎⌫⎋←↑↓→]+/g) || [];
    return labels.map(function(label, index) {
      return {
        label: label,
        gap: /^\s+$/.test(label),
        separator: label === "then" || (label === "/" && index > 0 && index < labels.length - 1)
      };
    });
  }
  readonly property var tokens: keyTokens(text)
  readonly property real contentHeight: flow.implicitHeight
  implicitHeight: contentHeight
  implicitWidth: {
    var total = 0
    var count = 0
    for (var i = 0; i < fragments.count; i++) {
      var item = fragments.itemAt(i)
      if (item && item.implicitWidth > 0) {
        total += item.implicitWidth
        count++
      }
    }
    return total + Math.max(0, count - 1) * flow.spacing
  }

  FontMetrics {
    id: metrics
    font.family: root.fontFamily
    font.pixelSize: Math.max(root.fontSize, root.symbolSize, root.returnSize)
  }

  Flow {
    id: flow
    width: root.width
    spacing: 2
    Repeater {
      id: fragments
      model: root.tokens
      delegate: Item {
        id: fragment
        required property var modelData
        readonly property bool gap: modelData.gap
        readonly property bool separator: modelData.separator
        readonly property bool isReturn: modelData.label === "⏎"
        readonly property bool symbol: /^[⌃⌥⇧❖⇥⏎⌫⎋←↑↓→]$/.test(modelData.label)
        implicitWidth: gap ? (modelData.label === "\u202f" ? 0 : 3) : label.implicitWidth + (separator ? 0 : 4)
        width: Math.min(implicitWidth, flow.width)
        height: Math.max(metrics.height, label.implicitHeight) + (gap || separator ? 0 : 2)
        Rectangle {
          anchors.fill: parent
          visible: !fragment.gap && !fragment.separator
          radius: 3
          color: Qt.rgba(root.color.r, root.color.g, root.color.b, 0.10)
          border.width: 1
          border.color: Qt.rgba(root.color.r, root.color.g, root.color.b, 0.35)
        }
        Text {
          id: label
          visible: !fragment.gap
          width: Math.max(0, parent.width - (fragment.separator ? 0 : 4))
          anchors.horizontalCenter: parent.horizontalCenter
          anchors.verticalCenter: parent.verticalCenter
          anchors.verticalCenterOffset: fragment.isReturn ? root.returnOffset : 0
          text: fragment.modelData.label
          textFormat: Text.PlainText
          color: root.color
          font.family: root.fontFamily
          font.pixelSize: fragment.isReturn ? root.returnSize : fragment.symbol ? root.symbolSize : root.fontSize
          wrapMode: Text.Wrap
        }
      }
    }
  }
}
