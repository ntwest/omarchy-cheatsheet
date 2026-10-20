import QtQuick
import "ShortcutTransforms.js" as Shortcuts

// Shared key/action geometry. Hosts supply their typography and spacing.
Item {
  id: root
  property string keys: ""
  property string action: ""
  property color foreground: "white"
  property string fontFamily: "sans-serif"
  property string keyFontFamily: "monospace"
  property int fontSize: 12
  property int symbolSize: 14
  property int returnSize: 16
  property real returnOffset: 2
  property real keyHorizontalPadding: 8
  property real keyVerticalPadding: 4
  property real actionGap: 5
  property real actionTopMargin: 2

  implicitHeight: Math.max(keyChip.height, actionLabel.implicitHeight + actionTopMargin)

  Item {
    id: keyChip
    width: Math.min(root.width * 0.45, keysLabel.implicitWidth + root.keyHorizontalPadding)
    height: keysLabel.contentHeight + root.keyVerticalPadding

    KeyCombo {
      id: keysLabel
      objectName: "keysLabel"
      anchors.centerIn: parent
      width: Math.max(0, parent.width - root.keyHorizontalPadding)
      text: Shortcuts.compactKeys(root.keys)
      color: root.foreground
      fontFamily: root.keyFontFamily
      fontSize: root.fontSize
      symbolSize: root.symbolSize
      returnSize: root.returnSize
      returnOffset: root.returnOffset
    }
  }

  Text {
    id: actionLabel
    objectName: "actionLabel"
    anchors.left: keyChip.right
    anchors.leftMargin: root.actionGap
    anchors.right: parent.right
    y: root.actionTopMargin
    textFormat: Text.PlainText
    text: root.action
    color: root.foreground
    opacity: 0.72
    font.family: root.fontFamily
    font.pixelSize: root.fontSize
    wrapMode: Text.WordWrap
  }
}
