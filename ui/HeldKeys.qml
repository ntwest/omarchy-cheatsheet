import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io
import "../lib/HyprctlLua.js" as HyprctlLua

Item {
  id: root
  property bool listening: false
  property bool sessionLocked: false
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
  property bool sawRealLock: false
  property bool watcherReady: false
  property bool watcherLocked: false
  property bool watcherSawLockThisRun: false
  property bool watcherRestartPending: false
  property bool unsupportedCompositor: false
  readonly property bool effectiveLocked: sessionLocked || watcherLocked || pausedForLock || !watcherReady
  property bool leaseActive: false
  property string phase: "idle"
  property int epoch: 0
  property int requestEpoch: 0
  property int consecutiveFailures: 0
  property int watcherFailures: 0
  readonly property int maxConsecutiveFailures: 5
  property bool backedOff: false
  readonly property string sourcePath: decodeURIComponent(String(Qt.resolvedUrl("HeldKeys.lua")).replace(/^file:\/\//, ""))
  readonly property string watcherPath: decodeURIComponent(String(Qt.resolvedUrl("../helper/lock_watcher.py")).replace(/^file:\/\//, ""))
  readonly property string genExpression: HyprctlLua.genExpression()
  readonly property string stopExpression: HyprctlLua.stopExpression()
  readonly property string lockExpression: HyprctlLua.lockExpression()

  function labels(codes) {
    return HyprctlLua.labelsForCodes(codes, root.layoutFamily, root.effectiveAltGr);
  }

  function recomputeKeys() {
    keys = heldCodes === "" ? {} : labels(heldCodes.split(",").map(Number));
  }

  onLayoutFamilyChanged: recomputeKeys()
  onEffectiveAltGrChanged: recomputeKeys()
  onEffectiveLockedChanged: {
    if (!effectiveLocked && listening && !unsupportedCompositor && (mainKeyboardName === "" || sawRealLock)) {
      sawRealLock = false;
      refreshLayout();
    }
  }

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

  function revokeLeaseOnLock() {
    leaseActive = false;
    if (lockRevoker.running) {
      lockRevoker.pending = true;
      return;
    }
    lockRevoker.pending = false;
    lockRevoker.retriesLeft = 2;
    lockRevoker.exec(["hyprctl", "repl", lockExpression]);
  }

  function enterLock() {
    epoch++;
    showCodes("");
    pausedForLock = true;
    sawRealLock = true;
    revokeLeaseOnLock();
  }

  function startReader(nextPhase, args) {
    phase = nextPhase;
    sample = "";
    requestEpoch = epoch;
    reader.exited = false;
    reader.streamDone = false;
    reader.lastExitCode = -1;
    reader.exec(["hyprctl"].concat(args));
  }

  function query() {
    if (reader.running)
      return;
    if (!listening || unsupportedCompositor) {
      leaseActive = false;
      startReader("stop", ["repl", stopExpression]);
      return;
    }
    if (sessionLocked || watcherLocked || !watcherReady) {
      showCodes("");
      pausedForLock = true;
      revokeLeaseOnLock();
      return;
    }
    // Fail closed: read lock state and lockGeneration atomically in one compositor turn.
    startReader("checkLock", ["--batch", "locked ; repl " + genExpression]);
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
    watcherReady = false;
    watcherLocked = false;
    watcherSawLockThisRun = false;
    watcherRestartPending = false;
    consecutiveFailures = 0;
    watcherFailures = 0;
    backedOff = false;
    watcherRestartTimer.stop();
    if (listening && !sessionLocked)
      refreshLayout();
    if (!listening)
      query();
    else if (sessionLocked)
      enterLock();
  }

  onSessionLockedChanged: {
    if (sessionLocked) {
      enterLock();
    } else if (listening && watcherReady && !watcherLocked && !backedOff && !unsupportedCompositor) {
      epoch++;
      query();
    }
  }

  Component.onDestruction: {
    if (leaseActive)
      Quickshell.execDetached(["hyprctl", "repl", stopExpression]);
  }

  Timer {
    id: watcherRestartTimer
    interval: 1500
    repeat: false
    onTriggered: {
      root.watcherRestartPending = false;
    }
  }

  Process {
    id: lockWatcher
    running: root.listening && !root.backedOff && !root.unsupportedCompositor && !root.watcherRestartPending
    command: ["python3", root.watcherPath]
    onStarted: {
      root.watcherSawLockThisRun = false;
    }
    stdout: SplitParser {
      onRead: function(line) {
        var state = String(line || "").trim();
        if (state === "ready") {
          root.watcherFailures = 0;
          root.watcherReady = true;
          // Hyprland sends "locked" before "ready" only when already locked.
          // If this watcher run saw no "locked" before "ready", the session is unlocked.
          root.watcherLocked = root.watcherSawLockThisRun;
          if (root.listening && !root.sessionLocked && !root.watcherLocked && !root.backedOff && !root.unsupportedCompositor) {
            root.epoch++;
            root.query();
          }
        } else if (state === "locked") {
          root.watcherSawLockThisRun = true;
          root.watcherLocked = true;
          root.enterLock();
        } else if (state === "unlocked") {
          root.watcherSawLockThisRun = false;
          root.watcherLocked = false;
          if (root.listening && root.watcherReady && !root.sessionLocked && !root.backedOff && !root.unsupportedCompositor) {
            root.epoch++;
            root.query();
          }
        }
      }
    }
    onExited: function(exitCode) {
      root.watcherReady = false;
      if (!root.listening || root.unsupportedCompositor)
        return;
      root.watcherLocked = true;
      root.enterLock();
      if (exitCode === 2) {
        // Compositor does not advertise hyprland_lock_notifier_v1: fail closed.
        root.unsupportedCompositor = true;
        return;
      }
      root.watcherFailures++;
      if (root.watcherFailures >= root.maxConsecutiveFailures) {
        root.backedOff = true;
      } else {
        root.watcherRestartPending = true;
        watcherRestartTimer.restart();
      }
    }
  }

  Process {
    id: lockRevoker
    property bool pending: false
    property int retriesLeft: 0
    onExited: function(exitCode) {
      if (pending) {
        pending = false;
        retriesLeft = 2;
        exec(["hyprctl", "repl", root.lockExpression]);
      } else if (exitCode !== 0 && retriesLeft > 0) {
        retriesLeft--;
        exec(["hyprctl", "repl", root.lockExpression]);
      }
    }
  }

  Connections {
    target: Hyprland
    enabled: root.listening && !root.effectiveLocked && !root.backedOff && !root.unsupportedCompositor
    function onRawEvent(event) {
      if (root.effectiveLocked || root.unsupportedCompositor)
        return;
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
    interval: 3000
    running: root.listening && root.watcherReady && !root.backedOff && !root.unsupportedCompositor && !root.sessionLocked && !root.watcherLocked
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
      if (root.phase === "poll" && (root.sessionLocked || root.watcherLocked || root.pausedForLock || !root.watcherReady)) {
        // Always revoke if a poll finished during or after a lock transition, even if epoch changed.
        root.revokeLeaseOnLock();
      }
      if (root.requestEpoch !== root.epoch) {
        Qt.callLater(root.query);
        return;
      }
      if (!root.listening || root.unsupportedCompositor)
        return;
      if (root.phase === "checkLock") {
        var checkMatch = lastExitCode === 0 ? root.sample.match(/^false\s+(\d+)$/) : null;
        if (checkMatch) {
          root.consecutiveFailures = 0;
          if (root.sessionLocked || root.watcherLocked || !root.watcherReady) {
            root.enterLock();
            return;
          }
          var gen = Number(checkMatch[1]);
          root.pausedForLock = false;
          root.leaseActive = true;
          root.startReader("poll", ["repl", HyprctlLua.pollExpression(root.sourcePath, gen)]);
        } else {
          // Fail closed on "true", unexpected output, or hyprctl error.
          root.showCodes("");
          root.pausedForLock = true;
          root.revokeLeaseOnLock();
          if (lastExitCode !== 0) {
            root.consecutiveFailures++;
            if (root.consecutiveFailures >= root.maxConsecutiveFailures)
              root.backedOff = true;
          } else {
            root.consecutiveFailures = 0;
          }
        }
        return;
      }
      if (root.phase === "poll") {
        if (root.sessionLocked || root.watcherLocked || root.pausedForLock || !root.watcherReady) {
          root.enterLock();
          return;
        }
        if (lastExitCode === 0) {
          root.consecutiveFailures = 0;
          if (root.sample === "unsupported") {
            root.unsupportedCompositor = true;
            root.leaseActive = false;
            root.showCodes("");
            return;
          }
          if (root.sample === "locked") {
            root.enterLock();
            return;
          }
          var result = root.sample.match(/^held:([\d,]*)$/);
          if (result)
            root.showCodes(result[1]);
          else
            root.showCodes("");
        } else {
          root.showCodes("");
          root.consecutiveFailures++;
          if (root.consecutiveFailures >= root.maxConsecutiveFailures)
            root.backedOff = true;
        }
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
