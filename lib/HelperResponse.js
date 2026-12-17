function isObject(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function validSections(sections) {
  return Array.isArray(sections) && sections.every(function(section) {
    return isObject(section) && (!('shortcuts' in section) ||
      (Array.isArray(section.shortcuts) && section.shortcuts.every(function(shortcut) {
        return isObject(shortcut) && typeof shortcut.keys === "string" && typeof shortcut.action === "string";
      })));
  });
}

function validLayer(layer) {
  return isObject(layer) && (!('app' in layer) || layer.app === null || isObject(layer.app)) &&
    (!('sections' in layer) || validSections(layer.sections));
}

function failure(message) {
  return { status: "failed", error: message };
}

function parse(raw) {
  try {
    var data = JSON.parse(String(raw || "").trim());
    if (!validLayer(data) || ('layers' in data &&
        (!Array.isArray(data.layers) || !data.layers.every(validLayer))) ||
        ('hyprland' in data && !validSections(data.hyprland)))
      throw new Error("Invalid shortcut response");
    return data;
  } catch (e) {
    return failure("Could not read helper output");
  }
}

function sanitizeDocsUrl(raw) {
  var url = String(raw || "").trim();
  if (!url || url.length > 300)
    return "";
  if (!/^https:\/\/[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::\d+)?(?:\/[^\s\x00-\x1f\x7f'"`$;|<>\\(){}]*)?$/.test(url))
    return "";
  return url;
}

function layers(data) {
  var entries = Array.isArray(data.layers) && data.layers.length ? data.layers :
    data.app || data.status === "failed" || data.error ? [data] : [];
  return entries.map(function(entry) {
    entry = entry && typeof entry === "object" ? entry : { status: "failed", error: "Invalid shortcut layer" };
    return {
      app: entry.app || null,
      status: String(entry.status || (entry.error ? "failed" : "")),
      error: String(entry.error || ""),
      source: String(entry.source || ""),
      docsUrl: sanitizeDocsUrl(entry.docsUrl),
      sections: Array.isArray(entry.sections) ? entry.sections : []
    };
  });
}

if (typeof module !== "undefined")
  module.exports = { parse, layers, failure, sanitizeDocsUrl };
