// Verified Omarchy 4.x manual links (https://omarchy.org/manual/<slug>/[#anchor]).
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

function makeLink(pageKey, anchor, topicOverride) {
  var page = PAGES[pageKey];
  if (!page)
    return null;
  var url = BASE_URL + page.slug + (anchor ? "#" + anchor : "");
  return { url: url, topic: topicOverride || page.topic };
}

// Section-level manual pages for Omarchy's built-in global tabs.
var SECTION_PAGES = {
  "Windows: focus": { page: "navigation", anchor: "moving-around", topic: "Windows & Workspaces — Moving around" },
  "Focus": { page: "navigation", anchor: "moving-around", topic: "Windows & Workspaces — Moving around" },
  "Desktop workspaces": { page: "navigation", anchor: "moving-around", topic: "Windows & Workspaces" },
  "Workspaces": { page: "navigation", anchor: "moving-around", topic: "Windows & Workspaces" },
  "Window controls": { page: "navigation", topic: "Windows & Workspaces" },
  "Window": { page: "navigation", topic: "Windows & Workspaces" },
  "Window size": { page: "hotkeys", anchor: "resizing-windows", topic: "Hotkeys — Resizing windows" },
  "Window groups": { page: "navigation", anchor: "grouping-windows", topic: "Windows & Workspaces — Grouping windows" },
  "Groups": { page: "navigation", anchor: "grouping-windows", topic: "Windows & Workspaces — Grouping windows" },
  "Notifications and reminders": { page: "notices", anchor: "notifications", topic: "Notifications & Notices" },
  "Notifications": { page: "notices", anchor: "notifications", topic: "Notifications & Notices" },
  "Bar, menus and look": { page: "topBar", topic: "The Top Bar" },
  "Bar and look": { page: "topBar", topic: "The Top Bar" },
  "Apps and shortcut help": { page: "guis", topic: "Desktop Apps" },
  "Apps": { page: "guis", topic: "Desktop Apps" },
  "Clipboard and capture": { page: "capture", topic: "Screenshots & Recording" },
  "Capture and tools": { page: "capture", topic: "Screenshots & Recording" },
  "Keys sent to the app": { page: "clipboard", topic: "Clipboard" },
  "Universal keys": { page: "clipboard", topic: "Clipboard" },
  "Dictation": { page: "dictation", anchor: "dictation", topic: "Dictation" },
  "Shortcut help": { page: "hotkeys", topic: "Hotkeys" },
  "Help": { page: "hotkeys", topic: "Hotkeys" },
  "Monitors and zoom": { page: "monitors", topic: "Monitors" },
  "Monitors": { page: "monitors", topic: "Monitors" },
  "Monitors and system": { page: "toggles", topic: "Toggles, Idle & the Screensaver" },
  "System": { page: "toggles", topic: "Toggles, Idle & the Screensaver" }
};

// Action-specific rules take priority over section defaults, deep-linking to exact anchors.
var ACTION_RULES = [
  // Reminders & notices
  { match: /\breminders?\b/i, page: "reminders" },
  { match: /silencing notifications/i, page: "notices", anchor: "silencing-notifications", topic: "Silencing notifications" },
  { match: /\bnotifications?\b|^Dismiss$/i, page: "notices", anchor: "notification-hotkeys", topic: "Notification hotkeys" },
  { match: /^Show time$/i, page: "notices", anchor: "date--time", topic: "Date & Time" },
  { match: /^Toggle weather$/i, page: "notices", anchor: "weather", topic: "Weather" },
  { match: /^(?:Show battery remaining|Battery left)$/i, page: "notices", anchor: "battery", topic: "Battery" },
  // Dock, top bar, themes, backgrounds, toggles
  { match: /^Dock:/i, page: "navigation", anchor: "the-dock", topic: "The dock" },
  { match: /^Toggle top bar$/i, page: "topBar", anchor: "hiding-the-bar", topic: "Hiding the bar" },
  { match: /^Bar panel\b/i, page: "topBar", anchor: "the-panels", topic: "The panels" },
  { match: /^Theme menu$/i, page: "themes" },
  { match: /^Background switcher$/i, page: "backgrounds" },
  { match: /^Toggle menu$/i, page: "toggles", anchor: "the-toggle-menu", topic: "The toggle menu" },
  { match: /nightlight/i, page: "toggles", anchor: "night-light", topic: "Night light" },
  { match: /locking on idle/i, page: "toggles", anchor: "idle", topic: "Idle" },
  { match: /^(?:Toggle window gaps|Toggle full screen desktop|Toggle transparency|Toggle window transparency)$/i, page: "toggles" },
  // Clipboard, OCR, Dictation, Capture, Emojis, Web App tools
  { match: /^Clipboard manager$/i, page: "clipboard", anchor: "clipboard-history", topic: "Clipboard history" },
  { match: /^(?:Universal (?:copy|cut|paste)|Copy \/ cut \/ paste|Select all)$/i, page: "clipboard" },
  { match: /\bOCR\b/i, page: "dictation", anchor: "text-extraction", topic: "Text Extraction (OCR)" },
  { match: /\bdictation\b/i, page: "dictation", anchor: "dictation", topic: "Dictation" },
  { match: /^Screenshot$/i, page: "capture", anchor: "screenshots", topic: "Screenshots" },
  { match: /^Screenrecording/i, page: "capture", anchor: "screen-recording", topic: "Screen recording" },
  { match: /webcam overlay|^Webcam size$/i, page: "capture", anchor: "the-webcam-overlay", topic: "The webcam overlay" },
  { match: /^Color picker$/i, page: "capture", anchor: "text-qr-codes-and-colors", topic: "Color picker" },
  { match: /^Transcode$/i, page: "capture", anchor: "transcoding-before-you-share", topic: "Transcoding" },
  { match: /^Share$/i, page: "capture", anchor: "sending-it-somewhere", topic: "Share" },
  { match: /^Capture menu$/i, page: "capture" },
  { match: /^Emojis$/i, page: "hotkeys", anchor: "quick-emojis", topic: "Quick Emojis" },
  { match: /^(?:Copy URL from Web App|Download Video from Web App|Download web video)$/i, page: "browsers", anchor: "copy-url-and-download-video", topic: "Copy URL and Download Video" },
  { match: /\bWeb App\b/i, page: "webApps" },
  // Audio, networking, power
  { match: /^(?:Audio|Switch audio output|Volume\b|Mute\b)/i, page: "topBar", anchor: "picking-where-sound-comes-out-and-goes-in", topic: "Sound & audio" },
  { match: /\bbluetooth\b/i, page: "topBar", anchor: "sound-and-bluetooth", topic: "Sound and Bluetooth" },
  { match: /\b(?:network|wi-fi)\b/i, page: "networking" },
  { match: /^Lock system$/i, page: "toggles", anchor: "the-lock-screen", topic: "The lock screen" },
  { match: /^(?:Power|Power menu|System menu)$/i, page: "power" },
  // Input, keyboard, touchpad, compose, caps lock
  { match: /\bcompose key\b/i, page: "input", anchor: "the-compose-key", topic: "The compose key" },
  { match: /\b(?:input language|keyboard layout)\b/i, page: "input", anchor: "keyboard-layouts", topic: "Keyboard layouts" },
  { match: /\btouchpad\b/i, page: "input", anchor: "trackpad-gestures", topic: "Trackpad" },
  { match: /\b(?:keyboard brightness|keyboard backlight|caps lock|terminal prefix)\b/i, page: "input" },
  // Monitors, brightness, display, zoom, scaling
  { match: /^(?!Keyboard ).*\bbrightness\b/i, page: "monitors", anchor: "controlling-brightness", topic: "Controlling brightness" },
  { match: /\b(?:scaling|scale (?:down|up))\b/i, page: "monitors", anchor: "scaling", topic: "Scaling" },
  { match: /\b(?:laptop display|mirror laptop)\b/i, page: "monitors", anchor: "extending-and-mirroring-laptop-displays", topic: "Laptop displays" },
  { match: /\b(?:previous|next) monitor\b/i, page: "monitors", anchor: "moving-between-screens", topic: "Moving between screens" },
  { match: /^(?!Keyboard ).*\b(?:monitor|display|zoom)\b/i, page: "monitors" },
  // Navigation specifics (groups, scratchpad, quake, pop, layout, monitors)
  { match: /\bgroup/i, page: "navigation", anchor: "grouping-windows", topic: "Grouping windows" },
  { match: /^Pop window/i, page: "navigation", anchor: "popping-windows", topic: "Popping windows" },
  { match: /\bscratchpad\b/i, page: "navigation", anchor: "scratchpad-workspace", topic: "Scratchpad workspace" },
  { match: /\bquake\b/i, page: "navigation", anchor: "quake-console", topic: "Quake console" },
  { match: /workspace layout/i, page: "navigation", anchor: "dwindle-vs-scrolling-layout", topic: "Dwindle vs scrolling layout" },
  { match: /floating\/tiling|^Float \/ tile$/i, page: "navigation", anchor: "floating-workspaces", topic: "Floating workspaces" },
  { match: /to .* monitor|^Window to screen$|^Workspace to screen$/i, page: "navigation", anchor: "more-than-one-monitor", topic: "More than one monitor" },
  { match: /\b(?:resize|nudge|± \d+ px|save \/ restore|expand window|shrink window)\b/i, page: "hotkeys", anchor: "resizing-windows", topic: "Resizing windows" },
  { match: /\b(?:window|workspace|full screen|full width|pseudo|split|follow:|stay:)\b/i, page: "navigation", anchor: "moving-around", topic: "Windows & Workspaces" },
  // Apps tab specifics (anchored to exact app sections in the manual)
  { match: /^Browser\b/i, page: "browsers" },
  { match: /^Terminal$/i, page: "terminal" },
  { match: /^Tmux$/i, page: "terminal", anchor: "tmux", topic: "Tmux" },
  { match: /^Tmux keybindings$/i, page: "hotkeys", anchor: "tmux", topic: "Tmux hotkeys" },
  { match: /^File manager/i, page: "guis", anchor: "files", topic: "Files" },
  { match: /^Herdr$/i, page: "tuis", anchor: "herdr", topic: "Herdr" },
  { match: /^Activity$/i, page: "tuis", anchor: "btop", topic: "Btop" },
  { match: /^Music TUI$/i, page: "tuis", anchor: "cliamp", topic: "Cliamp" },
  { match: /^Docker$/i, page: "tuis" },
  { match: /^Editor$/i, page: "neovim", anchor: "starting-neovim", topic: "Neovim" },
  { match: /^Agents?$/i, page: "ai", anchor: "launching-it", topic: "AI Agents" },
  { match: /^Calculator$/i, page: "guis", anchor: "omacalc", topic: "Omacalc" },
  { match: /^Omawrite$/i, page: "guis", anchor: "omawrite", topic: "Omawrite" },
  { match: /^Obsidian$/i, page: "guis", anchor: "obsidian", topic: "Obsidian" },
  { match: /^Signal$/i, page: "guis", anchor: "signal", topic: "Signal" },
  { match: /^Music$/i, page: "guis", anchor: "flowtunes", topic: "Flowtunes" },
  { match: /^(?:ChatGPT|Grok|YouTube|X$|X Post|WhatsApp|Google\b|Email|New email|Calendar)/i, page: "webApps", anchor: "the-web-apps-that-come-installed", topic: "Installed web apps" },
  { match: /^(?:Apps|Apps menu|Omarchy menu|Passwords|World clock)$/i, page: "guis" },
  { match: /\bkeybindings\b/i, page: "hotkeys" }
];

function manualLinkForSection(sectionTitle) {
  var title = String(sectionTitle || "").trim();
  if (!title || !Object.prototype.hasOwnProperty.call(SECTION_PAGES, title))
    return null;
  var spec = SECTION_PAGES[title];
  return makeLink(spec.page, spec.anchor, spec.topic);
}

function manualLinkFor(sectionTitle, rawAction) {
  var action = String(rawAction || "").trim();
  if (action) {
    for (var i = 0; i < ACTION_RULES.length; i++) {
      var rule = ACTION_RULES[i];
      if (rule.match.test(action))
        return makeLink(rule.page, rule.anchor, rule.topic);
    }
  }
  return manualLinkForSection(sectionTitle);
}

if (typeof module !== "undefined")
  module.exports = { BASE_URL, PAGES, manualLinkFor, manualLinkForSection };
