function configRoot(home, configured) {
  return String(configured || String(home || "") + "/.config");
}

function fileUrlToPath(url) {
  var value = String(url || "").trim();
  if (!value)
    return "";
  if (value.indexOf("file://") === 0)
    return decodeURIComponent(value.replace(/^file:\/\//, ""));
  return value;
}

function helper(home, configured, pluginUrl, overrideHelper) {
  var explicit = String(overrideHelper || "").trim();
  if (explicit)
    return explicit;
  var resolved = fileUrlToPath(pluginUrl);
  if (resolved)
    return resolved;
  return configRoot(home, configured) + "/omarchy/plugins/ntw.cheatsheet/helper/shortcuts.py";
}

function herdrSocket(home, configured, socket) {
  return String(socket || configRoot(home, configured) + "/herdr/herdr.sock");
}

if (typeof module !== "undefined")
  module.exports = { configRoot, fileUrlToPath, helper, herdrSocket };
