pragma ComponentBehavior: Bound
import QtQuick

// Use the same keycaps as shortcut rows and wrap complete key/name pairs.
Item {
  id: root
  property string fontFamily: "monospace"
  property int fontSize: 12
  property color color: "white"
  implicitHeight: legendFlow.implicitHeight

  Flow {
    id: legendFlow
    width: parent.width
    spacing: 6

    Repeater {
      model: [
        { key: "⌃", name: "Ctrl" },
        { key: "⌥", name: "Alt" },
        { key: "⇧", name: "Shift" },
        { key: "❖", name: "Super" },
        { key: "⇥", name: "Tab" },
        { key: "⏎", name: "Return" },
        { key: "⌫", name: "Backspace" },
        { key: "⎋", name: "Esc" }
      ]

      delegate: Row {
        required property var modelData
        spacing: 4
        height: Math.max(legendKey.implicitHeight, legendLabel.implicitHeight)

        KeyCombo {
          id: legendKey
          anchors.verticalCenter: parent.verticalCenter
          text: parent.modelData.key
          color: root.color
          fontFamily: root.fontFamily
          fontSize: root.fontSize
          symbolSize: root.fontSize + 2
          returnSize: root.fontSize + 4
        }

        Text {
          id: legendLabel
          anchors.verticalCenter: parent.verticalCenter
          text: parent.modelData.name
          textFormat: Text.PlainText
          color: root.color
          font.family: root.fontFamily
          font.pixelSize: root.fontSize
        }
      }
    }
  }
}
