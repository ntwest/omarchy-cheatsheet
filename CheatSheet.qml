import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import QtQuick
import qs.Commons
import qs.Ui

// Shared renderer for the cheat sheet rail.
//
// The content engine is funcoder.app-shortcuts: `shortcuts.py current` works
// out what the focused window actually is (a web app by site, the program in
// the foreground of a terminal, or the window's own app), returns its stored
// shortcuts, and hands back the Hyprland bindings alongside. Nothing here
// duplicates that logic — this is a narrow-column view over the same helper.
//
// Both entry points mount this: SidePanelPage.qml embeds it in gshulga's side
// panel, Panel.qml gives it a right-docked layer surface of its own.
Item {
  id: root

  // Host-driven. The rail only polls while it is actually on screen.
  property bool active: false

  readonly property string helper: {
    var home = String(Quickshell.env("HOME") || "")
    return home + "/.config/omarchy/plugins/funcoder.app-shortcuts/shortcuts.py"
  }

  property bool loading: false
  property bool refreshQueued: false
  // One tab per app the focused window is showing, innermost first, then
  // Hyprland last: a terminal running herdr or tmux gives you the program in
  // the focused pane, the multiplexer, and Hyprland.
  property var layers: []
  property var hyprSections: []
  // Falls back to the first tab with something on it, so the rail is never a
  // blank column.
  property int tab: 0
  // Set once you pick a tab yourself, cleared when the focused window changes
  // what it is showing, so the fallback never overrides a deliberate choice.
  property bool tabPinned: false
  property string lastChainKey: ""

  property color foreground: Color.menu.text
  property color accent: Color.accent
  property string fontFamily: Style.font.menuFamily

  // The rail's own keys, read back out of the Hyprland bindings it just
  // fetched rather than hardcoded, so rebinding them in bindings.lua updates
  // the hint line instead of leaving it lying.
  property string toggleKeys: ""
  property string switchKeys: ""
  property string pageUpKeys: ""
  property string pageDownKeys: ""

  // Each of these reads tab and layers directly rather than chaining off one
  // another: a binding whose dependency is another var property holding a JS
  // object does not reliably see it change, which left half of them stale and
  // the tab switch showing one list for every tab.
  function layerAt(index) {
    return index >= 0 && index < layers.length ? layers[index] : null
  }

  readonly property bool showingApp: layerAt(tab) !== null
  readonly property var app: { var l = layerAt(tab); return l ? l.app : null }
  readonly property string status: { var l = layerAt(tab); return l ? String(l.status || "") : "" }
  readonly property string errorText: { var l = layerAt(tab); return l ? String(l.error || "") : "" }
  readonly property string source: { var l = layerAt(tab); return l ? String(l.source || "") : "" }
  readonly property var appSections: { var l = layerAt(tab); return l && Array.isArray(l.sections) ? l.sections : [] }
  readonly property string appName: { var l = layerAt(tab); return l ? layerName(l) : "No window" }
  readonly property var tabs: {
    var names = []
    for (var i = 0; i < layers.length; i++) names.push(layerName(layers[i]))
    names.push("Hyprland")
    return names
  }

  // Read tab through the same guard the others use. Indexing tabs directly
  // binds undefined for a frame whenever the chain gets shorter than the
  // current tab -- leaving a terminal running herdr drops three tabs to two
  // while tab is still 2 -- which QML reports as
  // "Unable to assign [undefined] to QString".
  readonly property string currentTabName: {
    var names = tabs
    return tab >= 0 && tab < names.length ? String(names[tab] || "") : ""
  }

  // ---- state -----------------------------------------------------------------

  function parse(raw) {
    try {
      return JSON.parse(String(raw || "").trim() || "{}")
    } catch (e) {
      return { status: "failed", error: "Could not read helper output" }
    }
  }

  // Look a binding up by the description it carries in bindings.lua. Matching
  // on the description, not the key, is what makes the hints survive a rebind.
  function keysFor(label, fallback) {
    for (var i = 0; i < hyprSections.length; i++) {
      var list = hyprSections[i].shortcuts || []
      for (var j = 0; j < list.length; j++) {
        if (String(list[j].action || "") === label) return String(list[j].keys || fallback)
      }
    }
    return fallback
  }

  function refresh() {
    if (!active) return
    // The helper can take a few seconds. Dropping a request that lands mid-call
    // leaves whatever was on screen before, which is how a reopen could show
    // stale content; queue it and run once the current call returns instead.
    if (currentProc.running) {
      refreshQueued = true
      return
    }
    loading = true
    currentProc.command = [helper, "current"]
    currentProc.running = true
  }

  function applyCurrent(raw) {
    var data = parse(raw)
    loading = false
    hyprSections = Array.isArray(data.hyprland) ? data.hyprland : []
    toggleKeys = keysFor("Cheat sheet", "SUPER SHIFT + K")
    switchKeys = keysFor("Cheat sheet: next tab", "SUPER SHIFT + BACKSLASH")
    pageUpKeys = keysFor("Cheat sheet: page up", "SUPER SHIFT + PAGE_UP")
    pageDownKeys = keysFor("Cheat sheet: page down", "SUPER SHIFT + PAGE_DOWN")
    var next = []
    if (Array.isArray(data.layers) && data.layers.length > 0) {
      for (var i = 0; i < data.layers.length; i++) next.push(toLayer(data.layers[i]))
    } else if (data.app) {
      // An older helper answers with one app and no layers.
      next.push(toLayer(data))
    }
    layers = next
    // An app met for the first time is looked up in the background; poll until
    // the answer lands so the rail fills in without another keypress.
    if (pendingIndex() >= 0) pollTimer.start()
    else pollTimer.stop()

    var chain = chainKey()
    if (chain !== lastChainKey) {
      lastChainKey = chain
      tabPinned = false
    }
    if (!tabPinned) tab = defaultTab()

    rebuild()
  }

  function layerName(entry) {
    var a = entry && entry.app
    return a ? String(a.name || a.key) : "No window"
  }

  function toLayer(data) {
    return {
      app: data.app || null,
      status: String(data.status || (data.error ? "failed" : "")),
      error: String(data.error || ""),
      source: String(data.source || ""),
      sections: Array.isArray(data.sections) ? data.sections : []
    }
  }

  function chainKey() {
    var keys = []
    for (var i = 0; i < layers.length; i++)
      keys.push(layers[i].app ? String(layers[i].app.key || "") : "")
    return keys.join(">")
  }

  function pendingIndex() {
    for (var i = 0; i < layers.length; i++)
      if (layers[i].status === "pending" && layers[i].app) return i
    return -1
  }

  // An app with no stored shortcuts — or one still being looked up — would
  // leave an empty column, so fall through to the next tab that has something.
  function defaultTab() {
    for (var i = 0; i < layers.length; i++)
      if (layers[i].sections.length > 0 || layers[i].status === "pending") return i
    return layers.length
  }

  function setTab(index) {
    tab = (index + tabs.length) % tabs.length
    tabPinned = true
    list.contentY = 0
    rebuild()
  }

  // Driven from a Hyprland bind through the shell IPC. The rail never takes
  // keyboard focus, so a global bind is the only way it can hear a keypress.
  // The mouse wheel still works directly — the surface masks no pointer input.
  function switchTab() {
    setTab(tab + 1)
  }

  // Leave a little overlap between pages so a shortcut never falls in the seam.
  function pageBy(direction) {
    var step = Math.max(Style.space(40), list.height * 0.9)
    var maxY = Math.max(0, list.contentHeight - list.height)
    list.contentY = Math.max(0, Math.min(maxY, list.contentY + direction * step))
  }

  function pageUp() { pageBy(-1) }
  function pageDown() { pageBy(1) }

  function relookup() {
    if (!showingApp || status === "pending") return
    Quickshell.execDetached([helper, "lookup", String(app.key), "--force", "--background"])
    var next = layers.slice()
    next[tab] = { app: app, status: "pending", error: "", source: source, sections: [] }
    layers = next
    rebuild()
    pollTimer.start()
  }

  function rebuild() {
    rowsModel.clear()
    var sections = showingApp ? appSections : hyprSections
    for (var i = 0; i < sections.length; i++) {
      var section = sections[i] || {}
      var shortcuts = Array.isArray(section.shortcuts) ? section.shortcuts : []
      if (shortcuts.length === 0) continue
      rowsModel.append({ header: true, title: String(section.title || ""), keys: "", action: "" })
      for (var j = 0; j < shortcuts.length; j++) {
        var s = shortcuts[j] || {}
        rowsModel.append({
          header: false,
          title: "",
          keys: String(s.keys || ""),
          action: String(s.action || "")
        })
      }
    }
  }

  function statusText() {
    if (loading) return "Reading…"
    if (status === "pending") return "Looking up with Claude…"
    if (status === "failed") return errorText !== "" ? errorText : "Lookup failed"
    if (!showingApp) return hyprSections.length === 0 ? "No bindings found" : "Your Hyprland bindings"
    if (!app) return "Nothing focused"
    if (status === "missing") return "No shortcuts stored yet"
    var key = String(app.key || "")
    if (app.kind === "web") return "Web app · " + key.replace(/^web:/, "")
    if (app.kind === "tui") return "In terminal · " + key.replace(/^tui:/, "")
    return "Application"
  }

  Component.onCompleted: if (active) herdrEvents.connected = true

  onActiveChanged: {
    herdrEvents.connected = active
    if (active) {
      refresh()
    } else {
      pollTimer.stop()
      refreshQueued = false
    }
  }

  ListModel { id: rowsModel }

  Process {
    id: currentProc
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: root.applyCurrent(text)
    }
    stderr: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var line = String(text).trim()
        if (line !== "") console.warn("ntw.cheatsheet: " + line)
      }
    }
    onExited: {
      root.loading = false
      if (root.refreshQueued) {
        root.refreshQueued = false
        root.refresh()
      }
    }
  }

  // Follow focus: the whole point of the rail is that it tracks whatever you
  // just switched to. Debounced so a burst of focus changes costs one call.
  Connections {
    target: ToplevelManager
    function onActiveToplevelChanged() {
      if (root.active) focusDebounce.restart()
    }
  }

  Timer {
    id: focusDebounce
    interval: 250
    onTriggered: root.refresh()
  }

  // herdr switches workspaces, tabs and panes inside one terminal window, so
  // focus never changes on Hyprland's side. Its socket API streams those
  // switches, plus a program starting or exiting in a pane; each one re-checks
  // through the same debounce as a focus change. Connected only while the
  // rail is on screen, and retried while herdr's server is not running.
  readonly property string herdrSocketPath: {
    var configured = String(Quickshell.env("HERDR_SOCKET_PATH") || "")
    if (configured !== "") return configured
    return String(Quickshell.env("HOME") || "") + "/.config/herdr/herdr.sock"
  }

  Socket {
    id: herdrEvents
    path: root.herdrSocketPath
    parser: SplitParser {
      onRead: function(line) {
        var message = null
        try { message = JSON.parse(line) } catch (e) { return }
        if (message && message.error)
          console.warn("ntw.cheatsheet: herdr refused the event subscription: " + JSON.stringify(message.error))
        if (message && message.event && root.active) focusDebounce.restart()
      }
    }
    onConnectionStateChanged: {
      if (connected) {
        write(JSON.stringify({
          id: "ntw.cheatsheet",
          method: "events.subscribe",
          params: { subscriptions: [
            { type: "workspace.focused" },
            { type: "tab.focused" },
            { type: "pane.focused" },
            { type: "pane.agent_detected" },
            { type: "pane.exited" }
          ] }
        }) + "\n")
        flush()
      } else if (root.active) {
        herdrReconnect.start()
      }
    }
    onError: function(error) {
      if (root.active) herdrReconnect.start()
    }
  }

  Timer {
    id: herdrReconnect
    interval: 5000
    onTriggered: {
      if (!root.active || herdrEvents.connected) return
      herdrEvents.connected = false
      herdrEvents.connected = true
    }
  }

  Timer {
    id: pollTimer
    interval: 2000
    repeat: true
    onTriggered: {
      if (!root.active) { stop(); return }
      root.refresh()
    }
  }

  // ---- view ------------------------------------------------------------------

  Column {
    anchors.fill: parent
    spacing: Style.spacing.sm

    // Header: which app this is for, and what state the lookup is in.
    Item {
      width: parent.width
      height: headerColumn.implicitHeight

      Column {
        id: headerColumn
        width: parent.width
        spacing: Style.space(2)

        Text {
          width: parent.width
          textFormat: Text.PlainText
          text: root.currentTabName
          color: root.foreground
          font.family: root.fontFamily
          font.pixelSize: Style.font.body
          font.bold: true
          elide: Text.ElideRight
        }

        Text {
          width: parent.width
          textFormat: Text.PlainText
          text: root.statusText()
          color: root.status === "failed" ? Color.urgent : root.foreground
          opacity: root.status === "failed" ? 0.9 : 0.55
          font.family: root.fontFamily
          font.pixelSize: Style.font.caption
          elide: Text.ElideRight
          wrapMode: Text.WordWrap
          maximumLineCount: 2
        }
      }

      MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        // Left cycles through the tabs, right forces a fresh lookup.
        onClicked: function(mouse) {
          if (mouse.button === Qt.RightButton) root.relookup()
          else root.setTab(root.tab + 1)
        }
      }
    }

    // Tab strip. Few enough entries that a row of pills reads better than a
    // selector, and they share the rail's width evenly.
    Row {
      width: parent.width
      spacing: Style.space(4)

      Repeater {
        model: root.tabs
        delegate: Rectangle {
          required property var modelData
          required property int index
          width: (root.width - Style.space(4) * (root.tabs.length - 1)) / root.tabs.length
          height: Math.max(Style.space(22), Style.font.caption + Style.space(10))
          radius: Style.cornerRadius > 0 ? height / 2 : 0
          color: root.tab === index
            ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.22)
            : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
          border.width: root.tab === index ? 1 : 0
          border.color: root.accent

          Text {
            anchors.centerIn: parent
            width: parent.width - Style.space(8)
            textFormat: Text.PlainText
            text: String(parent.modelData)
            color: root.foreground
            opacity: root.tab === parent.index ? 1.0 : 0.6
            font.family: root.fontFamily
            font.pixelSize: Style.font.caption
            horizontalAlignment: Text.AlignHCenter
            elide: Text.ElideRight
          }

          MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: root.setTab(parent.index)
          }
        }
      }
    }

    // The rail's own keys, spelled out under the tabs. Nothing else on screen
    // says how to switch, because the surface takes no keyboard focus. One
    // hint per line: the key names are long enough that a single centred line
    // wraps and strands the separator.
    Column {
      width: parent.width
      spacing: Style.space(1)

      Repeater {
        model: [
          { keys: root.switchKeys, label: "switch" },
          { keys: root.pageDownKeys, label: "page down" },
          { keys: root.pageUpKeys, label: "page up" },
          { keys: root.toggleKeys, label: "close" }
        ]
        delegate: Item {
          required property var modelData
          width: root.width
          height: hintKeys.implicitHeight
          visible: String(modelData.keys) !== ""

          Text {
            id: hintKeys
            anchors.left: parent.left
            textFormat: Text.PlainText
            text: String(parent.modelData.keys)
            color: root.foreground
            opacity: 0.55
            font.family: Style.font.monoFamily || root.fontFamily
            font.pixelSize: Style.font.caption
          }

          Text {
            anchors.right: parent.right
            anchors.left: hintKeys.right
            anchors.leftMargin: Style.space(4)
            textFormat: Text.PlainText
            text: String(parent.modelData.label)
            color: root.foreground
            opacity: 0.35
            font.family: root.fontFamily
            font.pixelSize: Style.font.caption
            horizontalAlignment: Text.AlignRight
            elide: Text.ElideRight
          }
        }
      }
    }

    // The list. A 10%-wide rail has no room for a keys column beside an action
    // column, so each shortcut stacks: key chip, then what it does under it.
    ListView {
      id: list
      width: parent.width
      height: parent.height - y
      clip: true
      spacing: Style.space(2)
      model: rowsModel
      boundsBehavior: Flickable.StopAtBounds

      delegate: Item {
        required property var model
        width: ListView.view ? ListView.view.width : 0
        height: model.header ? headerLabel.implicitHeight + Style.space(10) : rowColumn.implicitHeight + Style.space(6)

        Text {
          id: headerLabel
          visible: parent.model.header
          anchors.left: parent.left
          anchors.right: parent.right
          anchors.bottom: parent.bottom
          anchors.bottomMargin: Style.space(2)
          textFormat: Text.PlainText
          text: String(parent.model.title).toUpperCase()
          color: root.accent
          font.family: root.fontFamily
          font.pixelSize: Style.font.caption
          font.bold: true
          elide: Text.ElideRight
        }

        Column {
          id: rowColumn
          visible: !parent.model.header
          anchors.left: parent.left
          anchors.right: parent.right
          anchors.verticalCenter: parent.verticalCenter
          spacing: Style.space(1)

          Rectangle {
            width: Math.min(parent.width, keysLabel.implicitWidth + Style.space(10))
            height: keysLabel.implicitHeight + Style.space(4)
            radius: Math.round(Style.cornerRadius / 2)
            color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.10)

            Text {
              id: keysLabel
              anchors.centerIn: parent
              width: parent.width - Style.space(10)
              textFormat: Text.PlainText
              text: String(rowColumn.parent.model.keys)
              color: root.foreground
              font.family: Style.font.monoFamily || root.fontFamily
              font.pixelSize: Style.font.caption
              elide: Text.ElideRight
            }
          }

          Text {
            width: parent.width
            textFormat: Text.PlainText
            text: String(rowColumn.parent.model.action)
            color: root.foreground
            opacity: 0.72
            font.family: root.fontFamily
            font.pixelSize: Style.font.caption
            wrapMode: Text.WordWrap
            maximumLineCount: 3
            elide: Text.ElideRight
          }
        }
      }

      // Empty state doubles as the pending state: a first-time app shows this
      // until the background lookup writes its file.
      Text {
        anchors.centerIn: parent
        width: parent.width - Style.space(12)
        visible: rowsModel.count === 0
        textFormat: Text.PlainText
        text: root.loading || root.status === "pending"
          ? "…"
          : (root.tab === 0 && !root.app ? "Focus a window" : "Nothing to show")
        color: root.foreground
        opacity: 0.45
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        font.family: root.fontFamily
        font.pixelSize: Style.font.caption
      }
    }
  }
}
