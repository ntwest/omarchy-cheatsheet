import QtQuick
import qs.Commons

// Embedded page for gshulga.side-panel.
//
// The host owns the surface, the edge, the reserved space and the chrome; this
// is just an Item that fills whatever slot it is given. Side Panel calls
// initializeSidePanel() once after loading, then sidePanelActivate() /
// sidePanelDeactivate() as the panel opens and closes — which is exactly the
// signal the rail needs to start and stop polling.
Item {
  id: root

  // Set by the host when the page does not implement initializeSidePanel;
  // kept here so either injection path leaves the page in the same state.
  property var sidePanel: null
  property var sidePanelHost: null
  property var sidePanelItem: null
  property var bar: null
  property var settings: null
  property string pluginId: "ntw.cheatsheet"
  property var service: null

  function initializeSidePanel(context) {
    var ctx = context || ({})
    root.sidePanel = ctx.sidePanel || null
    root.sidePanelHost = ctx.sidePanel || null
    root.sidePanelItem = ctx.sidePanelItem || null
    root.bar = ctx.bar || null
    root.settings = ctx.settings || null
    root.pluginId = String(ctx.pluginId || "ntw.cheatsheet")
    root.service = ctx.service || null
  }

  function sidePanelActivate(context) {
    if (context) initializeSidePanel(context)
    sheet.active = true
    sheet.refresh()
  }

  function sidePanelDeactivate(reason) {
    sheet.active = false
  }

  // The adapter also accepts a plain open()/close() pair; wire them to the same
  // thing so the page behaves if it is ever mounted by the fallback path.
  function open() { sidePanelActivate(null) }
  function close() { sidePanelDeactivate("close") }

  CheatSheet {
    id: sheet
    anchors.fill: parent
    // The host already paints the card, so inherit its text color rather than
    // the menu palette the standalone panel uses.
    foreground: Color.popups.text
  }
}
