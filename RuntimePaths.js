function configRoot(home, configured) {
  return String(configured || String(home || "") + "/.config");
}

function helper(home, configured) {
  return configRoot(home, configured) + "/omarchy/plugins/funcoder.app-shortcuts/shortcuts.py";
}

function herdrSocket(home, configured, socket) {
  return String(socket || configRoot(home, configured) + "/herdr/herdr.sock");
}

if (typeof module !== "undefined")
  module.exports = { configRoot, helper, herdrSocket };
