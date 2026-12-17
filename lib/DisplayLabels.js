// Shorter labels for the cheat sheet. Grouping still uses the full action
// strings; this only changes what the rail draws.
var titles = {
  "Windows: focus": "Focus",
  "Window groups": "Groups",
  "Desktop workspaces": "Workspaces",
  "Window controls": "Window",
  "Window size": "Window size",
  "Window layout": "Window layout",
  "Keys sent to the app": "Universal keys",
  "Shortcut help": "Help",
  "Apps and shortcut help": "Apps",
  "Clipboard and capture": "Capture and tools",
  "Notifications and reminders": "Notifications",
  "Bar, menus and look": "Bar and look",
  "Monitors and zoom": "Monitors",
  "Monitors and system": "System",
  "Other desktop actions": "Other"
};

var actions = {
  "Previous / next window in workspace": "Previous / next window",
  "Move window into neighboring group": "To neighbor group",
  "Move active window out of group": "Leave group",
  "Previous / next window in group": "Previous / next in group",
  "Focus grouped window left / right": "Focus left / right in group",
  "Reorder window earlier / later": "Reorder in group",
  "Toggle window grouping": "Group windows",
  "Toggle window floating/tiling": "Float / tile",
  "Pop window out (float & pin)": "Float and pin",
  "Resize window by 20 pixels": "Nudge 20 pixels",
  "Move window to scratchpad": "To scratchpad",
  "Move window to Quake console": "To Quake console",
  "Minimize window to the dock": "Minimize to dock",
  "Move window to dock / scratchpad / Quake": "To dock / scratchpad / Quake",
  "Toggle window transparency": "Transparency",
  "Toggle transparency on a window": "Transparency",
  "Toggle window split": "Split direction",
  "Toggle scratchpad": "Show scratchpad",
  "Toggle Quake console": "Show Quake console",
  "Toggle scratchpad / Quake console": "Show scratchpad / Quake",
  "Cycle workspace layout / back": "Cycle layout / back",
  "Switch input language / back": "Input language / back",
  "Save / restore window width": "Save / restore width",
  "Toggle window gaps": "Window gaps",
  "Universal copy / cut / paste": "Copy / cut / paste",
  "Extract text (OCR) from screenshot": "OCR screenshot",
  "Monitor scaling down": "Scale down",
  "Monitor scaling up": "Scale up",
  "Toggle laptop display mirroring": "Mirror laptop screen",
  "Toggle locking on idle": "Lock when idle",
  "Show battery remaining": "Battery left",
  "Dismiss last / all notifications": "Dismiss notifications",
  "Toggle silencing notifications": "Silence notifications",
  "Invoke last notification": "Last notification",
  "Smaller / larger webcam overlay": "Webcam size",
  "Toggle single-window square aspect": "Square one window",
  "Download Video from Web App": "Download web video",
  "Scroll active workspace": "Scroll workspace",
  "Move workspace to monitor": "Workspace to screen",
  "Move window to monitor": "Window to screen"
};

// Rows that share a subgroup sit under one small label inside their section.
// The pixel steps come from Omarchy's resize binds in
// /usr/share/omarchy/default/hypr/bindings/tiling.lua (100, 25, and 300 px).
var subgroups = {
  "Window width": ["Adjust Width", "± 100 px"],
  "Window width a little": ["Adjust Width", "± 25 px"],
  "Window width a lot": ["Adjust Width", "± 300 px"],
  "Save / restore window width": ["Adjust Width", "Save / restore"],
  "Window height": ["Adjust Height", "± 100 px"],
  "Window height a little": ["Adjust Height", "± 25 px"],
  "Window height a lot": ["Adjust Height", "± 300 px"]
};

// Families of numbered rows share a subgroup; the rest of the action follows the label.
var subgroupPrefixes = [
  ["Move window silently to workspace ", "Move to Workspace", "Stay: "],
  ["Move window to workspace ", "Move to Workspace", "Follow: "]
];

function subgroupFor(action) {
  if (Object.prototype.hasOwnProperty.call(subgroups, action))
    return subgroups[action];
  for (var i = 0; i < subgroupPrefixes.length; i++) {
    var spec = subgroupPrefixes[i];
    if (action.indexOf(spec[0]) === 0)
      return [spec[1], spec[2] + action.slice(spec[0].length)];
  }
  return null;
}

var prefixes = [
  ["Move window silently to workspace ", "Quiet move to "],
  ["Move window to workspace ", "Move to "],
  ["Switch to workspace ", "Workspace "],
  ["Switch to group window ", "Group "],
  ["Cheat sheet: ", "Sheet: "]
];

function displayTitle(title) {
  var text = String(title || "");
  return Object.prototype.hasOwnProperty.call(titles, text) ? titles[text] : text;
}

function displayAction(action) {
  var text = String(action || "");
  if (Object.prototype.hasOwnProperty.call(actions, text))
    return actions[text];
  for (var i = 0; i < prefixes.length; i++) {
    if (text.indexOf(prefixes[i][0]) === 0)
      return prefixes[i][1] + text.slice(prefixes[i][0].length);
  }
  return text;
}

// A subgroup label row goes before the first row of each run of its subgroup.
// When manualLinks ({ manualLinkFor, manualLinkForSection }) is provided, each
// Omarchy section and shortcut row carries its verified manualUrl / manualTopic.
function displaySections(sections, manualLinks) {
  return (sections || []).map(function(section) {
    var rawTitle = String(section.title || "");
    var shortcuts = [];
    var current = "";
    (section.shortcuts || []).forEach(function(shortcut) {
      var action = String(shortcut.action || "");
      var sub = subgroupFor(action);
      var name = sub ? sub[0] : "";
      if (name !== "" && name !== current)
        shortcuts.push({ subheader: true, subgroup: name, title: name, keys: "", action: "" });
      current = name;
      var next = Object.assign({}, shortcut, { subgroup: name, action: sub ? sub[1] : displayAction(action) });
      if (manualLinks && typeof manualLinks.manualLinkFor === "function") {
        var link = manualLinks.manualLinkFor(rawTitle, action);
        if (link) {
          next.manualUrl = link.url;
          next.manualTopic = link.topic;
        }
      }
      shortcuts.push(next);
    });
    var result = { title: displayTitle(rawTitle), shortcuts: shortcuts };
    if (manualLinks && typeof manualLinks.manualLinkForSection === "function") {
      var secLink = manualLinks.manualLinkForSection(rawTitle);
      if (secLink) {
        result.manualUrl = secLink.url;
        result.manualTopic = secLink.topic;
      }
    }
    return result;
  });
}

if (typeof module !== "undefined")
  module.exports = { displayTitle, displayAction, displaySections, subgroupFor };
