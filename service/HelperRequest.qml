import QtQuick
import Quickshell.Io

// A bounded subprocess request. Report completion once, after both streams drain.
Item {
  id: root
  property int timeoutMs: 15000
  readonly property bool running: inFlight
  property bool inFlight: false
  property bool started: false
  property bool timedOut: false
  property int serial: 0
  property string output: ""
  signal finished(string output, string error)

  function start(command) {
    if (inFlight)
      return false;
    serial++;
    output = "";
    started = false;
    timedOut = false;
    inFlight = true;
    process.command = command;
    watchdog.restart();
    process.running = true;
    checkStart();
    return true;
  }

  function checkStart() {
    var request = serial;
    Qt.callLater(function() {
      if (request === serial && inFlight && !started && !process.running)
        complete("Could not start the shortcut helper. Is funcoder.app-shortcuts installed?");
    });
  }

  function complete(error) {
    if (!inFlight)
      return;
    watchdog.stop();
    inFlight = false;
    finished(output, error);
  }

  Timer {
    id: watchdog
    interval: Math.max(1, root.timeoutMs)
    onTriggered: {
      root.timedOut = true;
      if (process.running)
        process.signal(9);
      else
        root.complete("Shortcut helper timed out");
    }
  }

  Process {
    id: process
    onStarted: root.started = true
    onRunningChanged: if (!running && !root.started) root.checkStart()
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: root.output = text
    }
    stderr: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var message = String(text).trim();
        if (message !== "") console.warn("ntw.cheatsheet: " + message);
      }
    }
    onExited: function(exitCode, exitStatus) {
      var request = root.serial;
      Qt.callLater(function() {
        if (request !== root.serial || !root.inFlight)
          return;
        root.complete(root.timedOut ? "Shortcut helper timed out" :
          exitCode !== 0 || exitStatus !== 0 ? "Shortcut helper failed (exit code " + exitCode + ")" : "");
      });
    }
  }
}
