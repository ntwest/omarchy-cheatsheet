pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import "../lib/ShortcutTransforms.js" as Shortcuts

// Shared key/action geometry. Hosts supply their typography and spacing.
Item {
  id: root
  property string keys: ""
  property string action: ""
  property string manualUrl: ""
  property string manualTopic: ""
  property color foreground: "white"
  property color linkHoverColor: root.foreground
  property color tooltipBackground: "#1e1e2e"
  property color tooltipForeground: root.foreground
  property color tooltipBorder: root.linkHoverColor
  property color pressedColor: root.foreground
  property color chordPressedColor: root.pressedColor
  property var pressedKeys: ({})
  signal linkActivated(string url)
  property string layoutFamily: "qwerty"
  property string fontFamily: "sans-serif"
  property string keyFontFamily: "monospace"
  property int fontSize: 12
  property int symbolSize: 14
  property int returnSize: 16
  property real returnOffset: 2
  property real keyHorizontalPadding: 8
  property real keyVerticalPadding: 4
  property real actionGap: 5
  // One line, clipped, so a resize (window-gap toggle) cannot rewrap text
  // over the next row. sizeToText keeps the full line so a column can match it.
  property bool singleLine: false
  property bool sizeToText: false
  property bool showKeyTooltips: false
  readonly property var sharedChoices: keys.match(/^([^()]+?)\s*\(([^()]*\/[^()]*)\)$/)
  readonly property var alternatives: sharedChoices
    ? [sharedChoices[1].replace(/\s*\+\s*$/, "").trim(), "(" + sharedChoices[2] + ")"]
    : keys.split(/\s+\/\s+/)
  readonly property bool grouped: alternatives.length > 1
  readonly property real chordPadding: 0
  readonly property real chordHorizontalPadding: 3
  readonly property real dividerSpace: 5
  readonly property real keysWidth: {
    if (!grouped)
      return keysLabel.implicitWidth;
    var total = 0;
    for (var i = 0; i < choices.count; i++) {
      var item = choices.itemAt(i);
      if (item) total += item.implicitWidth;
    }
    return total;
  }
  readonly property real textWidth: keysWidth + keyHorizontalPadding + actionGap + actionMeasure.implicitWidth
  readonly property bool stacked: !singleLine && !sizeToText && keysWidth + keyHorizontalPadding > width * 0.45

  implicitWidth: sizeToText ? textWidth : 0
  implicitHeight: stacked ? keyChip.height + actionLabel.implicitHeight : Math.max(keyChip.height, actionLabel.implicitHeight)

  Text {
    id: actionMeasure
    visible: false
    text: root.action
    textFormat: Text.PlainText
    font.family: root.fontFamily
    font.pixelSize: root.fontSize
    wrapMode: Text.NoWrap
  }

  Item {
    id: keyChip
    y: root.stacked ? 0 : (parent.height - height) / 2
    width: root.stacked ? root.width : root.sizeToText
      ? root.keysWidth + root.keyHorizontalPadding
      : root.singleLine
        ? Math.min(root.keysWidth + root.keyHorizontalPadding, Math.max(0, root.width * 0.62))
        : Math.min(root.width * 0.45, root.keysWidth + root.keyHorizontalPadding)
    height: (root.grouped ? choiceFlow.implicitHeight : root.singleLine || root.sizeToText ? keysLabel.implicitHeight : keysLabel.contentHeight) + root.keyVerticalPadding
    clip: root.singleLine && !root.sizeToText

    KeyCombo {
      id: keysLabel
      visible: !root.grouped
      objectName: "keysLabel"
      anchors.centerIn: parent
      width: root.singleLine || root.sizeToText ? implicitWidth : Math.max(0, parent.width - root.keyHorizontalPadding)
      text: Shortcuts.compactKeys(root.keys, root.layoutFamily)
      color: root.foreground
      pressedColor: root.pressedColor
      chordPressedColor: root.chordPressedColor
      pressedKeys: root.pressedKeys
      fontFamily: root.keyFontFamily
      fontSize: root.fontSize
      symbolSize: root.symbolSize
      returnSize: root.returnSize
      returnOffset: root.returnOffset
      showKeyTooltips: root.showKeyTooltips
      tooltipBackground: root.tooltipBackground
      tooltipForeground: root.tooltipForeground
      tooltipBorder: root.tooltipBorder
    }
    Flow {
      id: choiceFlow
      objectName: "choiceFlow"
      visible: root.grouped
      anchors.centerIn: parent
      width: Math.max(0, parent.width - root.keyHorizontalPadding)
      Repeater {
        id: choices
        model: root.grouped ? root.alternatives : []
        delegate: Item {
          id: choice
          required property int index
          required property string modelData
          readonly property real inset: index > 0 ? (root.sharedChoices ? 3 : root.dividerSpace) : 0
          readonly property bool outlined: root.sharedChoices ? index > 0
            : chord.tokens.filter(token => !token.gap && !token.separator).length > 1
          readonly property real padding: outlined ? root.chordHorizontalPadding : 0
          implicitWidth: inset + chord.implicitWidth + 2 * padding
          width: Math.min(choiceFlow.width, implicitWidth)
          height: chord.contentHeight + 2 * root.chordPadding
          Rectangle {
            visible: choice.index > 0 && !root.sharedChoices
            x: Math.floor(choice.inset / 2)
            width: 1
            height: parent.height
            color: root.foreground
            opacity: 0.65
          }
          Rectangle {
            objectName: "chordOutline"
            visible: choice.outlined
            x: choice.inset
            y: -2
            width: Math.max(0, parent.width - x)
            height: parent.height + 4
            radius: 3
            color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
            border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.3)
          }
          KeyCombo {
            id: chord
            x: choice.inset + choice.padding
            y: root.chordPadding
            width: Math.max(0, parent.width - x - choice.padding)
            text: Shortcuts.compactKeys(choice.modelData, root.layoutFamily)
            color: root.foreground
            pressedColor: root.pressedColor
      chordPressedColor: root.chordPressedColor
            pressedKeys: root.pressedKeys
            fontFamily: root.keyFontFamily
            fontSize: root.fontSize
            symbolSize: root.symbolSize
            returnSize: root.returnSize
            returnOffset: root.returnOffset
            showKeyTooltips: root.showKeyTooltips
            tooltipBackground: root.tooltipBackground
            tooltipForeground: root.tooltipForeground
            tooltipBorder: root.tooltipBorder
            dividerOverhang: choice.outlined ? 2 : 0
            sharedPrefix: (root.sharedChoices && choice.index > 0) ? Shortcuts.compactKeys(root.alternatives[0], root.layoutFamily) : ""
            sharedSuffix: (root.sharedChoices && choice.index === 0 && root.alternatives.length > 1) ? Shortcuts.compactKeys(root.alternatives[1], root.layoutFamily) : ""
          }
        }
      }
    }
  }

  Text {
    id: actionLabel
    objectName: "actionLabel"
    x: root.stacked ? root.keyHorizontalPadding + root.actionGap : keyChip.width + root.actionGap
    y: root.stacked ? keyChip.height : (parent.height - height) / 2
    width: root.sizeToText
      ? Math.max(1, Math.min(actionMeasure.implicitWidth, Math.max(1, root.width - x)))
      : Math.max(0, root.width - x)
    textFormat: Text.PlainText
    text: root.action
    color: actionLinkMouse.containsMouse && root.manualUrl !== "" ? root.linkHoverColor : root.foreground
    opacity: actionLinkMouse.containsMouse && root.manualUrl !== "" ? 1.0 : 0.72
    font.family: root.fontFamily
    font.pixelSize: root.fontSize
    font.underline: actionLinkMouse.containsMouse && root.manualUrl !== ""
    wrapMode: root.sizeToText
      ? (width + 1 < actionMeasure.implicitWidth ? Text.WordWrap : Text.NoWrap)
      : root.singleLine ? Text.NoWrap : Text.WordWrap
    elide: !root.sizeToText && root.singleLine ? Text.ElideRight : Text.ElideNone
    maximumLineCount: !root.sizeToText && root.singleLine ? 1 : 100

    MouseArea {
      id: actionLinkMouse
      objectName: "manualLinkArea"
      anchors.fill: parent
      enabled: root.manualUrl !== ""
      hoverEnabled: enabled
      cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
      onClicked: root.linkActivated(root.manualUrl)
    }

    Loader {
      active: actionLinkMouse.containsMouse && root.manualUrl !== ""
      sourceComponent: ToolTip {
        objectName: "manualLinkTooltip"
        visible: true
        delay: 350
        text: root.manualTopic !== "" ? "Omarchy manual: " + root.manualTopic : "Open Omarchy manual"
        padding: 0
        background: Rectangle {
          color: root.tooltipBackground
          border.color: root.tooltipBorder
          border.width: 1
          radius: 4
        }
        contentItem: Text {
          text: root.manualTopic !== "" ? "Omarchy manual: " + root.manualTopic : "Open Omarchy manual"
          textFormat: Text.PlainText
          color: root.tooltipForeground
          font.family: root.fontFamily
          font.pixelSize: root.fontSize
          padding: 6
        }
      }
    }
  }
}
