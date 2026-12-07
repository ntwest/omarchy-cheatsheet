pragma ComponentBehavior: Bound
import QtQuick

// Use the same keycaps as shortcut rows and wrap complete key/name pairs.
Item {
  id: root
  property string fontFamily: "monospace"
  property int fontSize: 12
  property color color: "white"
  property color pressedColor: root.color
  property var pressedKeys: ({})
  property bool rightAltBound: false
  property var boundRightModifiers: ({})
  implicitWidth: {
    var width = 0;
    for (var child of legendFlow.children) {
      if (child.width > 0)
        width += (width > 0 ? legendFlow.spacing : 0) + child.width;
    }
    return width;
  }
  implicitHeight: legendFlow.implicitHeight

  Flow {
    id: legendFlow
    width: parent.width
    spacing: 6

    Repeater {
      model: {
        var claimed = root.boundRightModifiers || {};
        var modifiers = [
          { key: "⌃", rightKey: "R⌃", name: "Ctrl", id: "ctrl" },
          { key: "⌥", rightKey: "R⌥", name: "Alt", id: "alt" },
          { key: "⇧", rightKey: "R⇧", name: "Shift", id: "shift" },
          { key: "❖", rightKey: "R❖", name: "Super", id: "super" }
        ];
        var items = [];
        for (var i = 0; i < modifiers.length; i++) {
          var mod = modifiers[i];
          var altGrClaimed = mod.id === "alt" && claimed.altgr === true;
          var rightClaimed = claimed[mod.id] === true || altGrClaimed || (mod.id === "alt" && root.rightAltBound);
          items.push({ key: mod.key, name: (rightClaimed && !altGrClaimed) ? "L-" + mod.name : mod.name, locked: false });
          if (rightClaimed)
            items.push({ key: altGrClaimed ? "⇨" : mod.rightKey, name: altGrClaimed ? "AltGr" : "R-" + mod.name, locked: true });
        }
        return items.concat([
          { key: "⇥", name: "Tab", locked: false },
          { key: "⏎", name: "Return", locked: false },
          { key: "⌫", name: "Backspace", locked: false },
          { key: "⎋", name: "Esc", locked: false }
        ]);
      }

      delegate: Row {
        id: legendEntry
        required property var modelData
        spacing: 4
        height: Math.max(legendKey.implicitHeight, legendLabel.implicitHeight)

        KeyCombo {
          id: legendKey
          anchors.verticalCenter: parent.verticalCenter
          text: legendEntry.modelData.key
          color: root.color
          pressedColor: root.pressedColor
          pressedKeys: root.pressedKeys
          fontFamily: root.fontFamily
          fontSize: root.fontSize
          symbolSize: root.fontSize + 2
          returnSize: root.fontSize + 4
        }

        Text {
          id: legendLabel
          anchors.verticalCenter: parent.verticalCenter
          text: legendEntry.modelData.name
          textFormat: Text.PlainText
          color: root.color
          font.family: root.fontFamily
          font.pixelSize: root.fontSize
        }

        Text {
          objectName: "reservedBadge"
          visible: legendEntry.modelData.locked === true
          anchors.verticalCenter: parent.verticalCenter
          text: "\uf071"
          textFormat: Text.PlainText
          color: root.pressedColor
          font.family: root.fontFamily
          font.pixelSize: Math.max(8, root.fontSize - 1)
        }
      }
    }
  }
}
