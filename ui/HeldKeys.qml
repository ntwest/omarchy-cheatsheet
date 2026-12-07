import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io
import "../lib/HyprctlLua.js" as HyprctlLua

Item {
  id: root
  property bool listening: false
  property var keys: ({})
  property string heldCodes: ""
  property string layoutFamily: "qwerty"
  property string mainKeyboardName: ""
  property bool altGrLayout: false
  property var keymapHasAltGr: null
  property int layoutEpoch: 0
  property int layoutRequestEpoch: 0
  readonly property bool effectiveAltGr: keymapHasAltGr !== null ? keymapHasAltGr : altGrLayout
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

  function labels(codes) {
    return HyprctlLua.labelsForCodes(codes, root.layoutFamily, root.effectiveAltGr);
  }

  function recomputeKeys() {
    keys = heldCodes === "" ? {} : labels(heldCodes.split(",").map(Number));
  }

  onLayoutFamilyChanged: recomputeKeys()
  onEffectiveAltGrChanged: recomputeKeys()
  onPausedForLockChanged: if (!pausedForLock && listening) refreshLayout()

  function applyKeymap(keymapName) {
    if (!keymapName)
      return;
    root.layoutFamily = HyprctlLua.layoutFamily(keymapName);
    root.keymapHasAltGr = HyprctlLua.isAltGrKeymap(keymapName);
  }

  function refreshLayout() {
    if (!layoutReader.running) {
      layoutRequestEpoch = layoutEpoch;
      layoutReader.output = "";
      layoutReader.exited = false;
      layoutReader.streamDone = false;
      layoutReader.lastExitCode = -1;
      layoutReader.exec(["hyprctl", "devices", "-j"]);
    }
  }

  function query() {
    if (reader.running)
      return;
    sample = "";
    requestEpoch = epoch;
    reader.exited = false;
    reader.streamDone = false;
    reader.lastExitCode = -1;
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
    if (listening)
      refreshLayout();
    query();
  }

  Connections {
    target: Hyprland
    enabled: root.listening && !root.pausedForLock && !root.backedOff
    function onRawEvent(event) {
      if (event.name === "activelayout") {
        var comma = event.data.indexOf(",");
        if (comma >= 0) {
          var boardName = event.data.slice(0, comma);
          if (root.mainKeyboardName !== "" && boardName === root.mainKeyboardName) {
            root.layoutEpoch++;
            root.applyKeymap(event.data.slice(comma + 1));
          } else if (root.mainKeyboardName === "") {
            root.refreshLayout();
          }
        }
        return;
      }
      if (event.name !== "custom")
        return;
      var prefix = "ntw.cheatsheet:held:";
      if (event.data.indexOf(prefix) !== 0)
        return;
      root.showCodes(event.data.slice(prefix.length));
    }
  }

  Process {
    id: layoutReader
    property string output: ""
    property bool exited: false
    property bool streamDone: false
    property int lastExitCode: -1
    function finish() {
      if (!exited || !streamDone)
        return;
      if (lastExitCode === 0) {
        var info = HyprctlLua.parseMainKeyboard(output);
        if (info.name !== "")
          root.mainKeyboardName = info.name;
        if (root.layoutRequestEpoch === root.layoutEpoch && info.keymap !== "")
          root.applyKeymap(info.keymap);
      }
    }
    onStarted: {
      output = "";
      exited = false;
      streamDone = false;
      lastExitCode = -1;
    }
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        layoutReader.output = text;
        layoutReader.streamDone = true;
        layoutReader.finish();
      }
    }
    onExited: function(exitCode) {
      lastExitCode = exitCode;
      exited = true;
      finish();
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
    property bool exited: false
    property bool streamDone: false
    property int lastExitCode: -1
    function finish() {
      if (!exited || !streamDone)
        return;
      if (root.requestEpoch !== root.epoch) {
        Qt.callLater(root.query);
        return;
      }
      if (!root.listening)
        return;
      if (lastExitCode === 0) {
        root.consecutiveFailures = 0;
        var result = root.sample.match(/^false\s+held:([\d,]*)$/);
        var locked = root.sample === "true" || /^true\s/.test(root.sample);
        if (result)
          root.showCodes(result[1]);
        else if (locked)
          root.showCodes("");
        root.pausedForLock = locked;
      } else {
        root.showCodes("");
        root.pausedForLock = false;
        root.consecutiveFailures++;
        if (root.consecutiveFailures >= root.maxConsecutiveFailures)
          root.backedOff = true;
      }
    }
    onStarted: {
      root.sample = "";
      exited = false;
      streamDone = false;
      lastExitCode = -1;
    }
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        root.sample = text.trim();
        reader.streamDone = true;
        reader.finish();
      }
    }
    onExited: function(exitCode) {
      lastExitCode = exitCode;
      exited = true;
      finish();
    }
  }
}
