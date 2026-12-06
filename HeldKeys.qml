import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io
import "HyprctlLua.js" as HyprctlLua

Item {
  id: root
  property bool listening: false
  property var keys: ({})
  property string heldCodes: ""
  property string sample: ""
  property bool pausedForLock: false
  property int epoch: 0
  property int requestEpoch: 0
  property int consecutiveFailures: 0
  readonly property int maxConsecutiveFailures: 5
  property bool backedOff: false
  readonly property string sourcePath: decodeURIComponent(String(Qt.resolvedUrl("HeldKeys.lua")).replace(/^file:\/\//, ""))
  readonly property string pollExpression: HyprctlLua.pollExpression(sourcePath)
  readonly property string stopExpression: "hl._ntwCheatSheetHeld and hl._ntwCheatSheetHeld.stop()"

  // XKB keycodes for the English (US) layout. Modifier and navigation
  // positions are shared by the usual evdev layouts.
  function labels(codes) {
    var result = {};
    var special = {
      9: "⎋", 22: "⌫", 23: "⇥", 36: "⏎", 37: "⌃", 50: "⇧", 62: "⇧",
      64: "⌥", 65: "SPACE", 66: "CAPSLOCK", 104: "⏎", 105: "⌃", 108: "⌥",
      110: "HOME", 111: "↑", 112: "PG↑", 113: "←", 114: "→", 115: "END",
      116: "↓", 117: "PG↓", 118: "INS", 119: "DEL", 133: "❖", 134: "❖"
    };
    var rows = [
      [10, "1234567890-=", "!@#$%^&*()_+"],
      [24, "QWERTYUIOP[]", "          {}"],
      [38, "ASDFGHJKL;'", "         :\""],
      [49, "`", "~"],
      [51, "\\ZXCVBNM,./", "|       <>?"]
    ];
    var shifted = codes.includes(50) || codes.includes(62);
    for (var code of codes) {
      if (special[code])
        result[special[code]] = true;
      else if (code >= 67 && code <= 76)
        result["F" + (code - 66)] = true;
      else if (code === 95 || code === 96)
        result["F" + (code - 84)] = true;
      else {
        for (var row of rows) {
          var offset = code - row[0];
          if (offset < 0 || offset >= row[1].length)
            continue;
          result[row[1][offset]] = true;
          if (shifted && row[2][offset] !== " ")
            result[row[2][offset]] = true;
          break;
        }
      }
    }
    return result;
  }

  function query() {
    if (reader.running)
      return;
    sample = "";
    requestEpoch = epoch;
    var args = !listening ? ["repl", stopExpression]
      : pausedForLock ? ["locked"] : ["--batch", "locked ; repl " + pollExpression];
    reader.exec(["hyprctl"].concat(args));
  }

  function showCodes(codes) {
    if (codes === heldCodes)
      return;
    heldCodes = codes;
    keys = codes === "" ? {} : labels(codes.split(",").map(Number));
  }

  onListeningChanged: {
    epoch++;
    showCodes("");
    pausedForLock = false;
    consecutiveFailures = 0;
    backedOff = false;
    query();
  }

  Connections {
    target: Hyprland
    enabled: root.listening && !root.pausedForLock && !root.backedOff
    function onRawEvent(event) {
      if (event.name !== "custom")
        return;
      var prefix = "ntw.cheatsheet:held:";
      if (event.data.indexOf(prefix) !== 0)
        return;
      root.showCodes(event.data.slice(prefix.length));
    }
  }

  Timer {
    id: heartbeatTimer
    interval: root.pausedForLock ? 1000 : 5000
    running: root.listening && !root.backedOff
    repeat: true
    onTriggered: root.query()
  }

  Process {
    id: reader
    stdout: StdioCollector { onStreamFinished: root.sample = text.trim() }
    onExited: function(exitCode) {
      if (root.requestEpoch !== root.epoch) {
        Qt.callLater(root.query);
        return;
      }
      if (!root.listening)
        return;
      if (exitCode === 0) {
        root.consecutiveFailures = 0;
        var result = root.sample.match(/^false\s+held:([\d,]*)$/);
        root.showCodes(result ? result[1] : "");
        root.pausedForLock = root.sample === "true" || /^true\s/.test(root.sample);
      } else {
        root.showCodes("");
        root.pausedForLock = false;
        root.consecutiveFailures++;
        if (root.consecutiveFailures >= root.maxConsecutiveFailures)
          root.backedOff = true;
      }
    }
  }
}
