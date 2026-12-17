pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls

// Keep glyph placement independent of font baselines and rich-text line height.
Item {
  id: root
  property string text: ""
  property string fontFamily: "monospace"
  property color color: "white"
  property color pressedColor: root.color
  property color chordPressedColor: root.pressedColor
  property var pressedKeys: ({})
  property int fontSize: 12
  property int symbolSize: 14
  property int returnSize: 16
  property real returnOffset: 2
  property real dividerOverhang: 0
  property string sharedPrefix: ""
  property string sharedSuffix: ""
  property bool showKeyTooltips: false
  property color tooltipBackground: "#1e1e2e"
  property color tooltipForeground: root.color
  property color tooltipBorder: root.chordPressedColor

  function tooltipForToken(label) {
    var raw = String(label || "").trim();
    if (!raw)
      return "";
    var map = {
      "❖": "Super",
      "L❖": "Left Super",
      "R❖": "Right Super",
      "⌃": "Ctrl",
      "L⌃": "Left Ctrl",
      "R⌃": "Right Ctrl",
      "⌥": "Alt",
      "L⌥": "Left Alt",
      "R⌥": "Right Alt / AltGr",
      "⇧": "Shift",
      "L⇧": "Left Shift",
      "R⇧": "Right Shift",
      "⇨": "AltGr",
      "⇥": "Tab",
      "⏎": "Return / Enter",
      "⌫": "Backspace",
      "⎋": "Escape",
      "←": "Left Arrow",
      "→": "Right Arrow",
      "↑": "Up Arrow",
      "↓": "Down Arrow",
      "Pg↑": "Page Up",
      "Pg↓": "Page Down",
      "Del": "Delete",
      "Ins": "Insert",
      "Space": "Spacebar",
      "Arrows": "Arrow Keys"
    };
    if (map[raw])
      return map[raw];
    return raw;
  }
  function keyTokens(value) {
    var groups = String(value || "").split(/(\([^()]*\/[^()]*\))/);
    if (groups.length > 1) {
      var tokens = [];
      groups.forEach(function(part) {
        if (part.charAt(0) === "(" && part.charAt(part.length - 1) === ")") {
          if (tokens.length)
            tokens.push({ label: " ", gap: true, separator: false });
          part.slice(1, -1).split("/").forEach(function(choice, index) {
            if (index > 0)
              tokens.push({ label: "|", gap: false, separator: true });
            tokens = tokens.concat(keyTokens(choice.trim()));
          });
        } else {
          tokens = tokens.concat(keyTokens(part));
        }
      });
      return tokens;
    }
    var labels = String(value || "").match(/Pg[↑↓]|[LR][⌃⌥⇧❖]|[⌃⌥⇧❖⇨⇥⏎⌫⎋←↑↓→]|\u202f|\s+|[^\s⌃⌥⇧❖⇨⇥⏎⌫⎋←↑↓→]+/g) || [];
    var multiple = labels.some(function(label, index) {
      return label === "/" && index > 0 && index < labels.length - 1;
    });
    return labels.map(function(label, index) {
      var alternative = label === "/" && index > 0 && index < labels.length - 1;
      var holdPrefix = /^hold$/i.test(label) && index < labels.length - 1;
      if (multiple && label === "\u202f" && /^[⌃⌥⇧❖]$/.test(labels[index - 1] || "") &&
          !/^[⌃⌥⇧❖]$/.test(labels[index + 1] || ""))
        label = " ";
      return {
        label: holdPrefix ? "hold" : label === "then" ? "," : alternative ? "|" : label,
        gap: /^\s+$/.test(label),
        separator: holdPrefix || label === "then" || alternative,
        holdTag: holdPrefix
      };
    }).filter(function(token, index, tokens) {
      return !token.gap || !((tokens[index - 1] && tokens[index - 1].label === "|" && tokens[index - 1].separator) ||
        (tokens[index + 1] && tokens[index + 1].separator &&
          (tokens[index + 1].label === "|" || tokens[index + 1].label === ",")));
    });
  }
  function displayLabel(label) {
    return String(label || "").replace(/([\ue000-\uf8ff]|[\udb80-\udbbf][\udc00-\udfff])(?=[+-])/, "$1 ");
  }
  function tokenWidth(token) {
    if (token.separator && token.label === "|")
      return 3;
    if (token.gap)
      return token.label === "\u202f" ? 0 : 3;
    var text = displayLabel(token.label);
    var hasNerdIcon = /[\ue000-\uf8ff]|[\udb80-\udbbf][\udc00-\udfff]/.test(text);
    var fontMetrics = text === "⏎" ? returnMetrics :
      /^(?:[⌃⌥⇧❖⇨⇥⌫⎋←↑↓→\ue000-\uf8ff]|[\udb80-\udbbf][\udc00-\udfff])$/.test(text) ? symbolMetrics : textMetrics;
    var measured = 0;
    if (fontMetrics.font.pixelSize > 0) {
      measured = fontMetrics.advanceWidth(text);
      if (hasNerdIcon) {
        var br = fontMetrics.boundingRect(text);
        var tbr = fontMetrics.tightBoundingRect(text);
        var visual = Math.max(br.width, tbr.width, br.x + br.width, tbr.x + tbr.width);
        if (br.x < 0)
          visual += -br.x;
        else if (tbr.x < 0)
          visual += -tbr.x;
        measured = Math.max(measured, visual);
      }
    }
    return Math.ceil(measured) + (token.separator ? 0 : (hasNerdIcon ? 8 : 4));
  }
  function iconOffsetX(token) {
    if (!token || token.gap || token.separator || !/[\ue000-\uf8ff]|[\udb80-\udbbf][\udc00-\udfff]/.test(token.label))
      return 0;
    var text = displayLabel(token.label);
    var fontMetrics = text === "⏎" ? returnMetrics :
      /^(?:[⌃⌥⇧❖⇨⇥⌫⎋←↑↓→\ue000-\uf8ff]|[\udb80-\udbbf][\udc00-\udfff])$/.test(text) ? symbolMetrics : textMetrics;
    if (fontMetrics.font.pixelSize <= 0)
      return 0;
    var adv = fontMetrics.advanceWidth(text);
    var tbr = fontMetrics.tightBoundingRect(text);
    if (tbr.width <= 0)
      return 0;
    return -Math.round((tbr.x + tbr.width / 2) - (adv / 2));
  }
  function isTokenPressed(label) {
    const raw = String(label || "");
    const upper = raw.toUpperCase();
    if (root.pressedKeys[upper] === true)
      return true;
    if (upper === "ARROWS") {
      return root.pressedKeys["←"] === true || root.pressedKeys["→"] === true ||
        root.pressedKeys["↑"] === true || root.pressedKeys["↓"] === true;
    }
    const digitRange = raw.match(/^([0-9])(?:\.\.|[–-])([0-9])$/);
    if (digitRange) {
      const start = Number(digitRange[1]);
      const end = Number(digitRange[2]);
      if (end === 0 && start > 0) {
        for (let d = start; d <= 9; d++) {
          if (root.pressedKeys[String(d)] === true)
            return true;
        }
        return root.pressedKeys["0"] === true;
      }
      if (start <= end) {
        for (let d = start; d <= end; d++) {
          if (root.pressedKeys[String(d)] === true)
            return true;
        }
      }
    }
    const fnRange = upper.match(/^F(\d+)(?:\.\.|[–-])F?(\d+)$/);
    if (fnRange) {
      const startF = Number(fnRange[1]);
      const endF = Number(fnRange[2]);
      if (startF <= endF) {
        for (let f = startF; f <= endF; f++) {
          if (root.pressedKeys["F" + f] === true)
            return true;
        }
      }
    }
    return false;
  }
  function modifiersMatchSet(chordMods, sidedMods) {
    const allMods = ["❖", "⌃", "⌥", "⇧", "⇨"];
    for (let j = 0; j < allMods.length; j++) {
      const m = allMods[j];
      const held = root.pressedKeys[m] === true;
      const inChord = chordMods[m] === true;
      if (held !== inChord)
        return false;
    }
    for (const sided in sidedMods) {
      if (root.pressedKeys[sided] !== true)
        return false;
    }
    return true;
  }
  function chordModifiersMatch(tokenIndex) {
    const list = root.tokens;
    if (tokenIndex < 0 || tokenIndex >= list.length)
      return false;
    let start = tokenIndex;
    while (start > 0 && !list[start - 1].separator)
      start--;
    let end = tokenIndex;
    while (end + 1 < list.length && !list[end + 1].separator)
      end++;
    function collectMod(label, chordMods, sidedMods) {
      if (/^[⌃⌥⇧❖⇨]$/.test(label)) {
        chordMods[label] = true;
      } else if (/^[LR][⌃⌥⇧❖]$/.test(label)) {
        chordMods[label.charAt(1)] = true;
        sidedMods[label] = true;
      }
    }
    const baseMods = {};
    const baseSided = {};
    if (root.sharedPrefix !== "") {
      const prefixTokens = keyTokens(root.sharedPrefix);
      for (let p = 0; p < prefixTokens.length; p++) {
        if (!prefixTokens[p].gap && !prefixTokens[p].separator)
          collectMod(prefixTokens[p].label, baseMods, baseSided);
      }
    }
    for (let i = start; i <= end; i++) {
      const tok = list[i];
      if (tok.gap || tok.separator)
        continue;
      collectMod(tok.label, baseMods, baseSided);
    }
    if (root.sharedSuffix !== "") {
      const inner = root.sharedSuffix.replace(/^\(/, "").replace(/\)$/, "");
      const choices = inner.split("/");
      for (let c = 0; c < choices.length; c++) {
        const mods = Object.assign({}, baseMods);
        const sided = Object.assign({}, baseSided);
        const choiceTokens = keyTokens(choices[c].trim());
        for (let k = 0; k < choiceTokens.length; k++) {
          if (!choiceTokens[k].gap && !choiceTokens[k].separator)
            collectMod(choiceTokens[k].label, mods, sided);
        }
        if (modifiersMatchSet(mods, sided))
          return true;
      }
      return false;
    }
    return modifiersMatchSet(baseMods, baseSided);
  }
  readonly property var tokens: keyTokens(text)
  readonly property real contentHeight: flow.implicitHeight
  implicitHeight: contentHeight
  implicitWidth: {
    var total = 0
    var count = 0
    // Fixed legend keys can be sized before the Repeater creates its items.
    // Measure the tokens directly so their initial width cannot stay at zero.
    for (var i = 0; i < tokens.length; i++) {
      var token = tokens[i]
      var measuredWidth = root.tokenWidth(token)
      if (measuredWidth > 0) {
        total += measuredWidth
        count++
      }
    }
    return total + Math.max(0, count - 1) * flow.spacing
  }

  FontMetrics {
    id: textMetrics
    font.family: root.fontFamily
    font.pixelSize: root.fontSize
  }

  FontMetrics {
    id: symbolMetrics
    font.family: root.fontFamily
    font.pixelSize: root.symbolSize
  }

  FontMetrics {
    id: returnMetrics
    font.family: root.fontFamily
    font.pixelSize: root.returnSize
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
        required property int index
        required property var modelData
        readonly property bool gap: modelData.gap
        readonly property bool separator: modelData.separator
        readonly property bool divider: separator && modelData.label === "|"
        readonly property bool holdTag: modelData.holdTag === true
        readonly property bool grouping: separator && (modelData.label === "(" || modelData.label === ")")
        readonly property bool isReturn: modelData.label === "⏎"
        readonly property bool hasNerdIcon: /[\ue000-\uf8ff]|[\udb80-\udbbf][\udc00-\udfff]/.test(modelData.label)
        readonly property bool symbol: /^(?:[⌃⌥⇧❖⇨⇥⏎⌫⎋←↑↓→\ue000-\uf8ff]|[\udb80-\udbbf][\udc00-\udfff])$/.test(modelData.label)
        readonly property bool modifier: /^(?:[LR]?[⌃⌥⇧❖]|⇨)$/.test(modelData.label)
        readonly property bool pressed: !gap && !separator && root.isTokenPressed(modelData.label)
        readonly property bool chordMatched: pressed && root.chordModifiersMatch(index)
        readonly property color highlightColor: chordMatched ? root.chordPressedColor : root.pressedColor
        readonly property string tooltipText: (!gap && !separator) ? root.tooltipForToken(modelData.label) : ""
        implicitWidth: root.tokenWidth(modelData)
        width: Math.min(implicitWidth, flow.width)
        height: Math.max(metrics.height, label.implicitHeight) + (gap || (separator && !divider) ? 0 : 2)
        Rectangle {
          anchors.fill: parent
          visible: !fragment.gap && !fragment.separator
          radius: 3
          color: fragment.pressed ? Qt.rgba(fragment.highlightColor.r, fragment.highlightColor.g, fragment.highlightColor.b, fragment.chordMatched ? 0.35 : 0.28)
            : Qt.rgba(root.color.r, root.color.g, root.color.b, 0.10)
          border.width: 1
          border.color: fragment.pressed ? Qt.rgba(fragment.highlightColor.r, fragment.highlightColor.g, fragment.highlightColor.b, fragment.chordMatched ? 1.0 : 0.80)
            : Qt.rgba(root.color.r, root.color.g, root.color.b, 0.35)
        }
        Text {
          id: label
          visible: !fragment.gap && !fragment.divider
          width: Math.max(0, parent.width - (fragment.separator ? 0 : 4))
          anchors.horizontalCenter: parent.horizontalCenter
          anchors.horizontalCenterOffset: fragment.hasNerdIcon ? root.iconOffsetX(fragment.modelData) : 0
          anchors.verticalCenter: parent.verticalCenter
          anchors.verticalCenterOffset: fragment.isReturn ? root.returnOffset : 0
          horizontalAlignment: Text.AlignHCenter
          text: fragment.divider ? "" : root.displayLabel(fragment.modelData.label)
          textFormat: Text.PlainText
          color: root.color
          opacity: fragment.holdTag ? 0.65 : 1.0
          font.family: root.fontFamily
          font.pixelSize: fragment.holdTag ? Math.max(8, root.fontSize - 1) : fragment.grouping ? Math.max(root.fontSize, root.symbolSize, root.returnSize) + 4 : fragment.isReturn ? root.returnSize : fragment.symbol ? root.symbolSize : root.fontSize
          wrapMode: fragment.hasNerdIcon ? Text.NoWrap : Text.Wrap
        }
        Rectangle {
          objectName: "choiceDivider"
          visible: fragment.divider
          anchors.horizontalCenter: parent.horizontalCenter
          y: -root.dividerOverhang
          width: 1
          height: parent.height + 2 * root.dividerOverhang
          color: root.color
          opacity: 0.65
        }
        MouseArea {
          id: keyHoverArea
          anchors.fill: parent
          visible: root.showKeyTooltips && !fragment.gap && !fragment.separator
          enabled: visible
          hoverEnabled: true
          acceptedButtons: Qt.NoButton
        }
        Loader {
          active: keyHoverArea.visible && keyHoverArea.containsMouse && fragment.tooltipText !== ""
          sourceComponent: ToolTip {
            visible: true
            delay: 120
            text: fragment.tooltipText
            padding: 0
            background: Rectangle {
              color: root.tooltipBackground
              border.color: root.tooltipBorder
              border.width: 1
              radius: 3
            }
            contentItem: Text {
              text: fragment.tooltipText
              textFormat: Text.PlainText
              color: root.tooltipForeground
              font.family: root.fontFamily
              font.pixelSize: root.fontSize
              padding: 5
            }
          }
        }
      }
    }
  }
}
