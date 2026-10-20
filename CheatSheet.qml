import QtQuick
import qs.Commons as Commons
import "TabMemory.js" as TabMemory
import "ShortcutTransforms.js" as Shortcuts
import "HelperResponse.js" as Response
import "service" as Service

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
  objectName: "cheatSheet"
  readonly property var shortcutService: Service.ShortcutService

  // Host-driven. The rail only polls while it is actually on screen.
  property bool active: false
  property bool horizontal: false
  property string dockEdge: ""
  // Tower display policy only. Laptop Fn/media keys need their own review.
  property bool hideXf86Keys: shortcutService.hideXf86Keys
  onHideXf86KeysChanged: rebuild()
  signal dockRequested(string edge)

  property bool extraOptionsExpanded: false
  onExtraOptionsExpandedChanged: rebuild()

  readonly property bool loading: shortcutService.loading
  readonly property real scrollY: horizontal ? horizontalList.contentY : list.contentY
  // One tab per app the focused window is showing, innermost first, then
  // Hyprland last: a terminal running herdr or tmux gives you the program in
  // the focused pane, the multiplexer, and Hyprland.
  property var layers: []
  property var hyprSections: []
  property var sections: []
  readonly property var rows: Shortcuts.flattenSections(sections)
  // Falls back to the first tab with something on it, so the rail is never a
  // blank column.
  property int tab: 0
  property var displayedWindow: null
  property string displayedPaneId: ""
  property int displayedGeneration: -1
  property string terminalWindowClass: ""
  property string refreshError: ""

  property color foreground: Commons.Color.menu.text
  property color accent: Commons.Color.accent
  property string fontFamily: Commons.Style.font.menuFamily

  // The rail's own keys, read back out of the Hyprland bindings it just
  // fetched rather than hardcoded, so rebinding them in bindings.lua updates
  // the hint line instead of leaving it lying.
  property string toggleKeys: ""
  property string switchKeys: ""
  property string pageUpKeys: ""
  property string pageDownKeys: ""
  property string cycleEdgeKeys: ""
  property string extraOptionsKeys: ""

  function toggleExtraOptions() {
    root.extraOptionsExpanded = !root.extraOptionsExpanded;
  }

  // Each of these reads tab and layers directly rather than chaining off one
  // another: a binding whose dependency is another var property holding a JS
  // object does not reliably see it change, which left half of them stale and
  // the tab switch showing one list for every tab.
  function layerAt(index) {
    return index >= 0 && index < layers.length ? layers[index] : null;
  }

  readonly property bool showingApp: layerAt(tab) !== null
  readonly property var app: {
    var l = layerAt(tab);
    return l ? l.app : null;
  }
  readonly property string status: {
    if (refreshError !== "")
      return "failed";
    var l = layerAt(tab);
    return l ? String(l.status || "") : "";
  }
  readonly property string errorText: {
    if (refreshError !== "")
      return refreshError;
    var l = layerAt(tab);
    return l ? String(l.error || "") : "";
  }
  readonly property string source: {
    var l = layerAt(tab);
    return l ? String(l.source || "") : "";
  }
  readonly property var appSections: {
    var l = layerAt(tab);
    return l && Array.isArray(l.sections) ? l.sections : [];
  }
  readonly property string appName: {
    var l = layerAt(tab);
    return l ? Shortcuts.layerName(l, terminalWindowClass) : "No window";
  }
  readonly property var tabs: {
    var names = [];
    for (var i = 0; i < layers.length; i++)
      names.push(Shortcuts.layerName(layers[i], terminalWindowClass));
    names.push("Desktop");
    return names;
  }

  // Read tab through the same guard the others use. Indexing tabs directly
  // binds undefined for a frame whenever the chain gets shorter than the
  // current tab -- leaving a terminal running herdr drops three tabs to two
  // while tab is still 2 -- which QML reports as
  // "Unable to assign [undefined] to QString".
  readonly property string currentTabName: {
    var names = tabs;
    return tab >= 0 && tab < names.length ? String(names[tab] || "") : "";
  }

  // ---- state -----------------------------------------------------------------

  // Look a binding up by the description it carries in bindings.lua. Matching
  // on the description, not the key, is what makes the hints survive a rebind.
  function keysFor(label, fallback) {
    for (var i = 0; i < hyprSections.length; i++) {
      var list = hyprSections[i].shortcuts || [];
      for (var j = 0; j < list.length; j++) {
        if (String(list[j].action || "") === label)
          return String(list[j].keys || fallback);
      }
    }
    return fallback;
  }

  function applyCurrent(data, window, paneId, generation) {
    var previousKey = tabKeyAt(tab);
    var changedContext = displayedWindow !== window || displayedPaneId !== paneId;
    refreshError = !data.app && data.status === "failed" ? String(data.error || "Lookup failed") : "";
    terminalWindowClass = String((data.window || {}).class || "");
    hyprSections = Shortcuts.groupDesktopBindings(Array.isArray(data.hyprland) ? data.hyprland : []);
    toggleKeys = keysFor("Cheat sheet", "SUPER SHIFT + K");
    switchKeys = keysFor("Cheat sheet: next tab", "SUPER SHIFT + BACKSLASH");
    pageUpKeys = keysFor("Cheat sheet: page up", "SUPER SHIFT + PAGE_UP");
    pageDownKeys = keysFor("Cheat sheet: page down", "SUPER SHIFT + PAGE_DOWN");
    cycleEdgeKeys = keysFor("Cheat sheet: cycle edge", "SUPER CTRL SHIFT + K");
    extraOptionsKeys = keysFor("Cheat sheet: extra options", "SUPER CTRL SHIFT + BACKSLASH");
    layers = Response.layers(data);

    TabMemory.prune(shortcutService.windowSource.toplevels.values);
    displayedWindow = window;
    displayedPaneId = paneId;
    displayedGeneration = generation;
    var remembered = TabMemory.recall(window, paneId);
    tab = defaultTab();
    if (remembered === "desktop") {
      tab = layers.length;
    } else if (remembered !== "") {
      for (var j = 0; j < layers.length; j++) {
        if (tabKeyAt(j) === remembered) {
          tab = j;
          break;
        }
      }
    }

    if (changedContext || previousKey !== tabKeyAt(tab)) {
      list.contentY = 0;
      horizontalList.contentY = 0;
    }

    rebuild();
  }

  function tabKeyAt(index) {
    if (index === layers.length)
      return "desktop";
    var layer = layerAt(index);
    return layer && layer.app ? String(layer.app.key || "") : "";
  }

  // An app with no stored shortcuts — or one still being looked up — would
  // leave an empty column, so fall through to the next tab that has something.
  function defaultTab() {
    for (var i = 0; i < layers.length; i++)
      if (layers[i].sections.length > 0 || layers[i].status === "pending" || layers[i].status === "failed")
        return i;
    return layers.length;
  }

  function setTab(index) {
    tab = (index + tabs.length) % tabs.length;
    if (displayedWindow === shortcutService.windowSource.activeToplevel && displayedGeneration === shortcutService.contextGeneration)
      TabMemory.remember(displayedWindow, displayedPaneId, tabKeyAt(tab));
    list.contentY = 0;
    horizontalList.contentY = 0;
    rebuild();
  }

  // Driven from a Hyprland bind through the shell IPC. The rail never takes
  // keyboard focus, so a global bind is the only way it can hear a keypress.
  // The mouse wheel still works directly — the surface masks no pointer input.
  function switchTab() {
    setTab(tab + 1);
  }

  // Leave a little overlap between pages so a shortcut never falls in the seam.
  function pageBy(direction) {
    var view = horizontal ? horizontalList : list;
    var step = horizontal ? view.height : Math.max(Commons.Style.space(40), view.height * 0.9);
    var maxY = Math.max(0, view.contentHeight - view.height);
    view.contentY = Math.max(0, Math.min(maxY, view.contentY + direction * step));
  }

  function pageUp() {
    pageBy(-1);
  }
  function pageDown() {
    pageBy(1);
  }

  function relookup() {
    if (app && status !== "pending")
      shortcutService.relookup(String(app.key || ""));
  }

  function rebuild() {
    sections = Shortcuts.buildSections(showingApp ? appSections : hyprSections, {
      appKey: showingApp && app ? String(app.key || "") : "",
      hideXf86Keys: hideXf86Keys,
      expanded: extraOptionsExpanded
    });
  }

  function statusText() {
    if (loading)
      return "Reading…";
    if (status === "pending")
      return "Looking up with Claude…";
    if (status === "failed")
      return errorText !== "" ? errorText : "Lookup failed";
    if (!showingApp)
      return hyprSections.length === 0 ? "No bindings found" : "Your desktop shortcuts";
    if (!app)
      return "Nothing focused";
    if (status === "missing")
      return "No shortcuts stored yet";
    var key = String(app.key || "");
    if (app.kind === "web")
      return "Web app · " + key.replace(/^web:/, "");
    if (app.kind === "tui")
      return "In terminal · " + key.replace(/^tui:/, "");
    return "Application";
  }

  function refresh() {
    if (active)
      shortcutService.refresh();
  }

  function syncSnapshot() {
    var service = shortcutService;
    if (active && service.snapshotIsCurrent())
      applyCurrent(service.snapshot.data, service.snapshot.window, service.snapshot.paneId, service.snapshot.generation);
  }

  Component.onCompleted: {
    shortcutService.setActive(root, active);
    syncSnapshot();
  }
  Component.onDestruction: shortcutService.setActive(root, false)
  onActiveChanged: {
    shortcutService.setActive(root, active);
    syncSnapshot();
  }

  Connections {
    target: shortcutService
    function onSnapshotChanged() { root.syncSnapshot(); }
  }

  // ---- view ------------------------------------------------------------------

  Column {
    anchors.fill: parent
    spacing: root.horizontal ? Commons.Style.space(2) : Commons.Style.spacing.sm

    // In top/bottom mode the title and tabs share one compact header row.
    Item {
      width: parent.width
      height: root.horizontal ? Math.max(headerTitle.height, tabStrip.height) : headerTitle.height + Commons.Style.spacing.sm + tabStrip.height
      Item {
        id: headerTitle
        width: root.horizontal ? Math.min(Commons.Style.space(220), parent.width * 0.25) : parent.width
        height: headerColumn.implicitHeight

        Column {
          id: headerColumn
          width: parent.width
          spacing: Commons.Style.space(2)

          Text {
            width: parent.width
            textFormat: Text.PlainText
            text: root.currentTabName
            color: root.foreground
            font.family: root.fontFamily
            font.pixelSize: Commons.Style.font.body
            font.bold: true
            elide: Text.ElideRight
          }

          Text {
            width: parent.width
            textFormat: Text.PlainText
            text: root.statusText()
            color: root.status === "failed" ? Commons.Color.urgent : root.foreground
            opacity: root.status === "failed" ? 0.9 : 0.55
            font.family: root.fontFamily
            font.pixelSize: Commons.Style.font.caption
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
          onClicked: function (mouse) {
            if (mouse.button === Qt.RightButton)
              root.relookup();
            else
              root.setTab(root.tab + 1);
          }
        }
      }
      Row {
        id: tabStrip
        x: root.horizontal ? headerTitle.width + Commons.Style.space(12) : 0
        y: root.horizontal ? Math.max(0, (headerTitle.height - height) / 2) : headerTitle.height + Commons.Style.spacing.sm
        width: root.horizontal ? parent.width - x : parent.width
        spacing: Commons.Style.space(4)

        Repeater {
          model: root.tabs
          delegate: Rectangle {
            required property var modelData
            required property int index
            width: Math.min(root.horizontal ? Commons.Style.space(180) : tabStrip.width, (tabStrip.width - tabStrip.spacing * (root.tabs.length - 1)) / root.tabs.length)
            height: Math.max(Commons.Style.space(22), Commons.Style.font.caption + Commons.Style.space(10))
            radius: Commons.Style.cornerRadius > 0 ? height / 2 : 0
            color: root.tab === index ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.22) : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
            border.width: root.tab === index ? 1 : 0
            border.color: root.accent

            Text {
              anchors.centerIn: parent
              width: parent.width - Commons.Style.space(8)
              textFormat: Text.PlainText
              text: String(parent.modelData)
              color: root.foreground
              opacity: root.tab === parent.index ? 1.0 : 0.6
              font.family: root.fontFamily
              font.pixelSize: Commons.Style.font.caption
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

    }

    Flow {
      visible: root.dockEdge !== ""
      width: parent.width
      height: visible ? implicitHeight : 0
      spacing: Commons.Style.space(8)
      Repeater {
        model: ["right", "top", "bottom"]
        delegate: Text {
          required property string modelData
          text: modelData
          color: root.dockEdge === modelData ? root.accent : root.foreground
          opacity: root.dockEdge === modelData ? 1 : 0.6
          font.family: root.fontFamily
          font.pixelSize: Commons.Style.font.caption
          MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: root.dockRequested(parent.modelData)
          }
        }
      }

      KeyCombo {
        text: Shortcuts.compactKeys(root.cycleEdgeKeys)
        color: root.foreground
        opacity: 0.65
        fontFamily: Commons.Style.font.monoFamily || root.fontFamily
        fontSize: Commons.Style.font.caption
        symbolSize: Commons.Style.font.caption + Commons.Style.space(2)
        returnSize: Commons.Style.font.caption + Commons.Style.space(4)
      }
    }

    KeyLegend {
      width: parent.width
      color: root.foreground
      opacity: 0.7
      fontFamily: root.fontFamily
      fontSize: Commons.Style.font.caption
    }

    Item {
      width: parent.width
      height: Math.max(optionsLabel.implicitHeight, optionsKeys.implicitHeight)

      Text {
        id: optionsLabel
        width: Math.min(implicitWidth, Math.max(0, parent.width - optionsKeys.width - Commons.Style.space(6)))
        anchors.verticalCenter: parent.verticalCenter
        text: root.extraOptionsExpanded ? "Collapse options" : "Expand options"
        textFormat: Text.PlainText
        color: root.accent
        font.family: root.fontFamily
        font.pixelSize: Commons.Style.font.caption
        wrapMode: Text.WordWrap
      }

      KeyCombo {
        id: optionsKeys
        anchors.left: optionsLabel.right
        anchors.leftMargin: Commons.Style.space(6)
        anchors.verticalCenter: parent.verticalCenter
        text: Shortcuts.compactKeys(root.extraOptionsKeys)
        color: root.accent
        fontFamily: Commons.Style.font.monoFamily || root.fontFamily
        fontSize: Commons.Style.font.caption
        symbolSize: Commons.Style.font.caption + Commons.Style.space(2)
        returnSize: Commons.Style.font.caption + Commons.Style.space(4)
      }

      MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onClicked: root.toggleExtraOptions()
      }
    }

    // The rail's own keys, spelled out under the tabs. Nothing else on screen
    // says how to switch, because the surface takes no keyboard focus. One
    // hint per line: the key names are long enough that a single centred line
    // wraps and strands the separator.
    Column {
      width: parent.width
      spacing: Commons.Style.space(1)
      visible: !root.horizontal
      height: visible ? implicitHeight : 0

      Repeater {
        model: [
          {
            keys: root.switchKeys,
            label: "switch"
          },
          {
            keys: root.pageDownKeys,
            label: "page down"
          },
          {
            keys: root.pageUpKeys,
            label: "page up"
          },
          {
            keys: root.toggleKeys,
            label: "close"
          }
        ]
        delegate: Item {
          required property var modelData
          width: root.width
          height: hintKeys.implicitHeight
          visible: String(modelData.keys) !== ""

          KeyCombo {
            id: hintKeys
            anchors.left: parent.left
            text: Shortcuts.compactKeys(parent.modelData.keys)
            color: root.foreground
            opacity: 0.7
            fontFamily: Commons.Style.font.monoFamily || root.fontFamily
            fontSize: Commons.Style.font.caption
            symbolSize: Commons.Style.font.caption + Commons.Style.space(2)
            returnSize: Commons.Style.font.caption + Commons.Style.space(4)
          }

          Text {
            anchors.right: parent.right
            anchors.left: hintKeys.right
            anchors.leftMargin: Commons.Style.space(4)
            textFormat: Text.PlainText
            text: String(parent.modelData.label)
            color: root.foreground
            opacity: 0.35
            font.family: root.fontFamily
            font.pixelSize: Commons.Style.font.caption
            horizontalAlignment: Text.AlignRight
            elide: Text.ElideRight
          }
        }
      }
    }

    // Compact keys and actions share a row; both wrap in a narrow rail.
    Item {
      width: parent.width
      height: parent.height - y

      ListView {
        id: list
        objectName: "shortcutList"
        visible: !root.horizontal
        width: parent.width
        height: parent.height
        clip: true
        spacing: Commons.Style.space(1)
        model: root.rows
        boundsBehavior: Flickable.StopAtBounds

        delegate: Item {
          required property var modelData
          width: ListView.view ? ListView.view.width : 0
          height: modelData.header ? headerLabel.implicitHeight + Commons.Style.space(8) : rowColumn.implicitHeight + Commons.Style.space(3)

          Text {
            id: headerLabel
            visible: parent.modelData.header
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.bottomMargin: Commons.Style.space(2)
            textFormat: Text.PlainText
            text: String(parent.modelData.title).toUpperCase()
            color: root.accent
            font.family: root.fontFamily
            font.pixelSize: Commons.Style.font.caption
            font.bold: true
            elide: Text.ElideRight
          }

          ShortcutRow {
            id: rowColumn
            visible: !parent.modelData.header
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            keys: String(parent.modelData.keys)
            action: String(parent.modelData.action)
            foreground: root.foreground
            fontFamily: root.fontFamily
            keyFontFamily: Commons.Style.font.monoFamily || root.fontFamily
            fontSize: Commons.Style.font.caption
            symbolSize: Commons.Style.font.caption + Commons.Style.space(2)
            returnSize: Commons.Style.font.caption + Commons.Style.space(4)
            returnOffset: Commons.Style.space(2)
            keyHorizontalPadding: Commons.Style.space(8)
            keyVerticalPadding: Commons.Style.space(4)
            actionGap: Commons.Style.space(5)
            actionTopMargin: Commons.Style.space(2)
          }
        }

        // Empty state doubles as the pending state: a first-time app shows this
        // until the background lookup writes its file.
        Text {
          anchors.centerIn: parent
          width: parent.width - Commons.Style.space(12)
          visible: root.rows.length === 0
          textFormat: Text.PlainText
          text: root.loading || root.status === "pending" ? "…" : (root.tab === 0 && !root.app ? "Focus a window" : "Nothing to show")
          color: root.foreground
          opacity: 0.45
          horizontalAlignment: Text.AlignHCenter
          wrapMode: Text.WordWrap
          font.family: root.fontFamily
          font.pixelSize: Commons.Style.font.caption
        }
      }

      Flickable {
        id: horizontalList
        objectName: "shortcutBlocks"
        visible: root.horizontal
        width: parent.width
        height: parent.height
        clip: true
        contentWidth: width
        contentHeight: sectionBlocks.implicitHeight
        flickableDirection: Flickable.VerticalFlick
        boundsBehavior: Flickable.StopAtBounds

        Flow {
          id: sectionBlocks
          width: horizontalList.width
          flow: Flow.LeftToRight
          spacing: 0

          Repeater {
            model: root.sections
            delegate: Item {
              id: sectionBlock
              required property var modelData
              width: Math.min(sectionBlocks.width, sectionColumn.childrenRect.width + Commons.Style.space(18))
              height: horizontalList.height

              Text {
                id: sectionHeading
                width: parent.width
                text: String(sectionBlock.modelData.title).toUpperCase()
                textFormat: Text.PlainText
                color: root.accent
                font.family: root.fontFamily
                font.pixelSize: Commons.Style.font.caption
                font.bold: true
                elide: Text.ElideRight
              }

              // Wrap complete section blocks across the panel. Their content
              // stays vertical, so paging and the wheel both move up/down.
              Flow {
                id: sectionColumn
                anchors.top: sectionHeading.bottom
                anchors.topMargin: Commons.Style.space(3)
                anchors.left: parent.left
                height: Math.max(1, sectionBlock.height - sectionHeading.height - Commons.Style.space(3))
                flow: Flow.TopToBottom
                spacing: Commons.Style.space(2)

                Repeater {
                  model: sectionBlock.modelData.shortcuts
                  delegate: ShortcutRow {
                    required property var modelData
                    width: Math.min(Commons.Style.space(280), horizontalList.width - Commons.Style.space(18))
                    height: implicitHeight
                    keys: String(modelData.keys)
                    action: String(modelData.action)
                    foreground: root.foreground
                    fontFamily: root.fontFamily
                    keyFontFamily: Commons.Style.font.monoFamily || root.fontFamily
                    fontSize: Commons.Style.font.caption
                    symbolSize: Commons.Style.font.caption + Commons.Style.space(2)
                    returnSize: Commons.Style.font.caption + Commons.Style.space(4)
                    returnOffset: Commons.Style.space(2)
                    keyHorizontalPadding: Commons.Style.space(8)
                    keyVerticalPadding: Commons.Style.space(2)
                    actionGap: Commons.Style.space(5)
                    actionTopMargin: 0
                  }
                }
              }
            }
          }
        }
      }

      Text {
        anchors.centerIn: horizontalList
        width: parent.width - Commons.Style.space(12)
        visible: root.horizontal && root.sections.length === 0
        text: root.loading || root.status === "pending" ? "…" : (root.tab === 0 && !root.app ? "Focus a window" : "Nothing to show")
        textFormat: Text.PlainText
        color: root.foreground
        opacity: 0.45
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        font.family: root.fontFamily
        font.pixelSize: Commons.Style.font.caption
      }
    }
  }
}
