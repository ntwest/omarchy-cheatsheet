// Verified Omarchy 4.x manual links (https://omarchy.org/manual/<slug>/).
// Pure ES5 JS shared by QML (QJSEngine) and Node unit tests.

var BASE_URL = "https://omarchy.org/manual/";

var PAGES = {
  navigation: { slug: "navigation/", topic: "Windows & Workspaces" },
  topBar: { slug: "the-top-bar/", topic: "The Top Bar" },
  hotkeys: { slug: "hotkeys/", topic: "Hotkeys" },
  clipboard: { slug: "unified-clipboard-history/", topic: "Clipboard" },
  notices: { slug: "notices/", topic: "Notifications & Notices" },
  reminders: { slug: "reminders/", topic: "Reminders" },
  capture: { slug: "screenshots-recording/", topic: "Screenshots & Recording" },
  dictation: { slug: "text-extraction-dictation/", topic: "Text Extraction & Dictation" },
  toggles: { slug: "toggles-idle-screensaver/", topic: "Toggles, Idle & the Screensaver" },
  browsers: { slug: "browsers/", topic: "Browsers" },
  webApps: { slug: "web-apps/", topic: "Web Apps" },
  guis: { slug: "guis/", topic: "Desktop Apps" },
  terminal: { slug: "terminal/", topic: "Terminal" },
  tuis: { slug: "tuis/", topic: "Terminal Apps" },
  neovim: { slug: "neovim/", topic: "Neovim" },
  ai: { slug: "ai/", topic: "AI Agents" },
  monitors: { slug: "monitors/", topic: "Monitors" },
  input: { slug: "keyboard-mouse-trackpad/", topic: "Keyboard, Mouse, Trackpad" },
  networking: { slug: "networking/", topic: "Networking" },
  power: { slug: "system-sleep/", topic: "Power, Sleep & Hibernation" },
  themes: { slug: "themes/", topic: "Themes" },
  backgrounds: { slug: "backgrounds/", topic: "Backgrounds" }
};

function makeLink(pageKey) {
  var page = PAGES[pageKey];
  if (!page)
    return null;
  return { url: BASE_URL + page.slug, topic: page.topic };
}

// Section-level manual pages for Omarchy's built-in global tabs.
var SECTION_PAGES = {
  "Windows: focus": "navigation",
  "Focus": "navigation",
  "Desktop workspaces": "navigation",
  "Workspaces": "navigation",
  "Window controls": "navigation",
  "Window": "navigation",
  "Window size": "navigation",
  "Window groups": "navigation",
  "Groups": "navigation",
  "Notifications and reminders": "notices",
  "Notifications": "notices",
  "Bar, menus and look": "topBar",
  "Bar and look": "topBar",
  "Apps and shortcut help": "guis",
  "Apps": "guis",
  "Clipboard and capture": "capture",
  "Capture and tools": "capture",
  "Keys sent to the app": "clipboard",
  "Universal keys": "clipboard",
  "Dictation": "dictation",
  "Shortcut help": "hotkeys",
  "Help": "hotkeys",
  "Monitors and zoom": "monitors",
  "Monitors": "monitors",
  "Monitors and system": "toggles",
  "System": "toggles"
};

// Action-specific rules take priority over section defaults.
var ACTION_RULES = [
  // Reminders vs notifications
  { match: /\breminders?\b/i, page: "reminders" },
  { match: /\bnotifications?\b|^Dismiss$|^Show time$|^Toggle weather$/i, page: "notices" },
  // Themes, backgrounds, bar, dock, toggles
  { match: /^Theme menu$/i, page: "themes" },
  { match: /^Background switcher$/i, page: "backgrounds" },
  { match: /^(?:Toggle top bar|Bar panel\b|Dock:)/i, page: "topBar" },
  { match: /^(?:Toggle menu|Toggle window gaps|Toggle full screen desktop|Toggle locking on idle|Toggle nightlight|Toggle transparency|Toggle window transparency)$/i, page: "toggles" },
  // Clipboard vs OCR vs Dictation vs Capture vs Web App tools
  { match: /^(?:Clipboard manager|Universal (?:copy|cut|paste)|Copy \/ cut \/ paste|Select all)$/i, page: "clipboard" },
  { match: /\b(?:OCR|dictation)\b/i, page: "dictation" },
  { match: /^(?:Screenshot|Screenrecording|Capture menu|Color picker|Share|Transcode|.*webcam overlay|Webcam size)/i, page: "capture" },
  { match: /\bWeb App\b|^Download web video$/i, page: "webApps" },
  // Input, keyboard, touchpad, compose, caps lock
  { match: /\b(?:input language|keyboard layout|keyboard brightness|keyboard backlight|touchpad|compose key|caps lock|terminal prefix)\b/i, page: "input" },
  // Monitors, brightness, display, zoom, scaling
  { match: /^(?!Keyboard ).*\b(?:monitor|display|brightness|zoom|scaling|scale (?:down|up)|mirror laptop)\b/i, page: "monitors" },
  // Networking & Bluetooth
  { match: /\b(?:network|wi-fi|bluetooth)\b/i, page: "networking" },
  // Power, lock, sleep, battery
  { match: /^(?:Lock system|Power|Power menu|System menu|Show battery remaining|Battery left)$/i, page: "power" },
  // Apps tab specifics
  { match: /^Browser\b/i, page: "browsers" },
  { match: /^Terminal$/i, page: "terminal" },
  { match: /^(?:File manager|Tmux|Herdr|Activity|Docker|Music TUI)\b/i, page: "tuis" },
  { match: /^Editor$/i, page: "neovim" },
  { match: /^(?:Agents?|ChatGPT|Grok)$/i, page: "ai" },
  { match: /^(?:YouTube|X$|X Post|WhatsApp|Signal|Google\b|Email|New email)/i, page: "webApps" },
  { match: /^(?:Apps|Apps menu|Omarchy menu|Obsidian|Omawrite|Passwords|Calculator|Calendar|World clock|Music)$/i, page: "guis" },
  // Help & keybindings
  { match: /\bkeybindings\b/i, page: "hotkeys" },
  // Navigation, windows, workspaces, groups, resize
  { match: /\b(?:window|workspace|group|scratchpad|quake|full screen|full width|float|pseudo|split|nudge|± \d+ px|save \/ restore|follow:|stay:)\b/i, page: "navigation" }
];

function manualLinkForSection(sectionTitle) {
  var title = String(sectionTitle || "").trim();
  if (!title || !Object.prototype.hasOwnProperty.call(SECTION_PAGES, title))
    return null;
  return makeLink(SECTION_PAGES[title]);
}

function manualLinkFor(sectionTitle, rawAction) {
  var action = String(rawAction || "").trim();
  if (action) {
    for (var i = 0; i < ACTION_RULES.length; i++) {
      if (ACTION_RULES[i].match.test(action))
        return makeLink(ACTION_RULES[i].page);
    }
  }
  return manualLinkForSection(sectionTitle);
}

if (typeof module !== "undefined")
  module.exports = { BASE_URL, PAGES, manualLinkFor, manualLinkForSection };
