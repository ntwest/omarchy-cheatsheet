pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls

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
  property var boundRightModifierActions: ({})
  property color tooltipBackground: "#1e1e1e"
  property color tooltipForeground: root.color
  property color tooltipBorder: root.pressedColor
  implicitWidth: {
    var width = 0;
    for (var child of legendFlow.children) {
      if (child.width > 0)
        width += (width > 0 ? legendFlow.spacing : 0) + child.width;
    }
    return width;
  }
  implicitHeight: legendFlow.implicitHeight

  function reservedModifierTooltip(mod, altGrClaimed, actions) {
    var boundAction = String(actions[altGrClaimed ? "altgr" : mod.id] || "").trim();
    if (altGrClaimed) {
      return boundAction !== ""
        ? "AltGr is bound directly to " + boundAction + ". It is separate from Alt."
        : "AltGr (ISO Level 3 Shift) is bound directly and is separate from Alt.";
    }
    return boundAction !== ""
      ? "Right " + mod.name + " is bound directly to " + boundAction + ". Use Left " + mod.name + " for regular " + mod.name + " shortcuts."
      : "Right " + mod.name + " is bound directly. Use Left " + mod.name + " for regular " + mod.name + " shortcuts.";
  }

  Flow {
    id: legendFlow
    width: parent.width
    spacing: 6

    Repeater {
      model: {
        var claimed = root.boundRightModifiers || {};
        var actions = root.boundRightModifierActions || {};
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
          items.push({ key: mod.key, name: (rightClaimed && !altGrClaimed) ? "L-" + mod.name : mod.name, locked: false, tooltip: "" });
          if (rightClaimed) {
            items.push({
              key: altGrClaimed ? "⇨" : mod.rightKey,
              name: altGrClaimed ? "AltGr" : "R-" + mod.name,
              locked: true,
              tooltip: reservedModifierTooltip(mod, altGrClaimed, actions)
            });
          }
        }
        return items.concat([
          { key: "⇥", name: "Tab", locked: false, tooltip: "" },
          { key: "⏎", name: "Return", locked: false, tooltip: "" },
          { key: "⌫", name: "Backspace", locked: false, tooltip: "" },
          { key: "⎋", name: "Esc", locked: false, tooltip: "" }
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

        HoverHandler {
          id: legendHover
          enabled: legendEntry.modelData.locked === true
          cursorShape: enabled ? Qt.WhatsThisCursor : Qt.ArrowCursor
        }

        ToolTip {
          objectName: "reservedTooltip"
          visible: legendHover.hovered && legendEntry.modelData.tooltip !== ""
          delay: 200
          text: legendEntry.modelData.tooltip
          padding: 0
          background: Rectangle {
            color: root.tooltipBackground
            border.color: root.tooltipBorder
            border.width: 1
            radius: 4
          }
          contentItem: Text {
            text: legendEntry.modelData.tooltip
            textFormat: Text.PlainText
            color: root.tooltipForeground
            font.family: root.fontFamily
            font.pixelSize: root.fontSize
            wrapMode: Text.WordWrap
            padding: 6
            width: Math.min(implicitWidth, 240)
          }
        }
      }
    }
  }
}
