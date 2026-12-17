// Lua text sent through `hyprctl --batch`.
//
// Hyprland parses each batch command on its own. A command that contains "/"
// has every letter before its first space read as a flag, so "repl ..." turns
// on "r" (reload everything) and rebuilds the keyboard map on every poll.
// On 2026-12-06 that reload crashed Hyprland 0.56.2 during an upgrade. Keep
// "/" and ";" (the batch separator) out of the command by writing them as Lua
// decimal escapes.

function luaString(value) {
  return '"' + String(value)
    .replace(/\\/g, "\\\\")
    .replace(/"/g, '\\"')
    .replace(/\n/g, "\\n")
    .replace(/\//g, "\\047")
    .replace(/;/g, "\\059") + '"';
}

function pollExpression(sourcePath, expectedGen) {
  var genArg = typeof expectedGen === "number" && isFinite(expectedGen) ? String(Math.floor(expectedGen)) : "";
  return "(hl._ntwCheatSheetHeld and hl._ntwCheatSheetHeld.pushEvents " +
    "and hl._ntwCheatSheetHeld.version == 8 " +
    "and hl._ntwCheatSheetHeld or dofile(" + luaString(sourcePath) + ")).poll(" + genArg + ")";
}

function genExpression() {
  return "hl._ntwCheatSheetHeld and hl._ntwCheatSheetHeld.version == 8 and hl._ntwCheatSheetHeld.gen() or 0";
}

function stopExpression() {
  return "hl._ntwCheatSheetHeld and hl._ntwCheatSheetHeld.stop()";
}

function lockExpression() {
  return "hl._ntwCheatSheetHeld and (hl._ntwCheatSheetHeld.lock and hl._ntwCheatSheetHeld.lock() or hl._ntwCheatSheetHeld.stop())";
}

function layoutFamily(keymapName) {
  var name = String(keymapName || "").toLowerCase();
  if (/\b(?:french|belgian|azerty)\b/.test(name) && !/\b(?:bepo|bépo|canada|canadian|swiss|switzerland|qwerty)\b/.test(name))
    return "azerty";
  if (/\b(?:german|austrian|swiss|switzerland|czech|slovak|hungarian|croatian|slovenian|serbian|bosnian|qwertz)\b/.test(name) && !/\bqwerty\b/.test(name))
    return "qwertz";
  return "qwerty";
}

function isAltGrKeymap(keymapName) {
  var name = String(keymapName || "").toLowerCase();
  if (!name)
    return null;
  if (/\b(?:altgr|intl|international)\b/.test(name) || /\benglish\s*\(\s*uk\b/.test(name))
    return true;
  if (/\benglish\s*\(\s*us\s*\)/.test(name))
    return false;
  if (/\b(?:german|austrian|swiss|switzerland|french|belgian|swedish|norwegian|danish|finnish|spanish|italian|portuguese|czech|slovak|polish|hungarian|dutch|croatian|slovenian|serbian|bosnian|estonian|latvian|lithuanian|icelandic|irish|romanian|turkish|greek|bulgarian)\b/.test(name))
    return true;
  return null;
}

function parseMainKeyboard(devicesJson) {
  try {
    var parsed = JSON.parse(String(devicesJson || ""));
    var boards = parsed && Array.isArray(parsed.keyboards) ? parsed.keyboards : [];
    for (var i = 0; i < boards.length; i++) {
      if (boards[i] && boards[i].main && boards[i].active_keymap)
        return { name: String(boards[i].name || ""), keymap: String(boards[i].active_keymap) };
    }
    for (var j = 0; j < boards.length; j++) {
      if (boards[j] && boards[j].active_keymap)
        return { name: String(boards[j].name || ""), keymap: String(boards[j].active_keymap) };
    }
  } catch (e) {
    return { name: "", keymap: "" };
  }
  return { name: "", keymap: "" };
}

function parseActiveKeymap(devicesJson) {
  return parseMainKeyboard(devicesJson).keymap;
}

function addRowLabels(result, code, rows, shifted) {
  for (var r = 0; r < rows.length; r++) {
    var row = rows[r];
    var offset = code - row[0];
    if (offset < 0 || offset >= row[1].length)
      continue;
    var base = row[1][offset];
    if (base !== " ")
      result[base.toUpperCase()] = true;
    if (shifted && row[2][offset] !== " ")
      result[row[2][offset].toUpperCase()] = true;
    break;
  }
}

function addCodeLabels(result, code, special, rows, shifted) {
  if (special[code]) {
    for (var s = 0; s < special[code].length; s++)
      result[special[code][s]] = true;
    if (code === 94 && shifted)
      result[">"] = true;
  } else if (code >= 67 && code <= 76) {
    result["F" + (code - 66)] = true;
  } else if (code === 95 || code === 96) {
    result["F" + (code - 84)] = true;
  } else {
    addRowLabels(result, code, rows, shifted);
  }
}

function labelsForCodes(codes, layout, isAltGr) {
  var family = layout === "azerty" || layout === "qwertz" ? layout : "qwerty";
  var result = {};
  var special = {
    9: ["⎋"], 22: ["⌫"], 23: ["⇥"], 36: ["⏎"],
    37: ["⌃", "L⌃"], 50: ["⇧", "L⇧"], 62: ["⇧", "R⇧"],
    64: ["⌥", "L⌥"], 65: ["SPACE"], 66: ["CAPSLOCK"],
    94: ["<"], 104: ["⏎"], 105: ["⌃", "R⌃"],
    108: isAltGr ? ["⇨", "ALTGR"] : ["⌥", "R⌥"],
    110: ["HOME"], 111: ["↑"], 112: ["PG↑"], 113: ["←"], 114: ["→"],
    115: ["END"], 116: ["↓"], 117: ["PG↓"], 118: ["INS"], 119: ["DEL"],
    133: ["❖", "L❖"], 134: ["❖", "R❖"]
  };
  var rowsByFamily = {
    qwerty: [
      [10, "1234567890-=", "!@#$%^&*()_+"],
      [24, "QWERTYUIOP[]", "          {}"],
      [38, "ASDFGHJKL;'", "         :\""],
      [49, "`", "~"],
      [51, "\\ZXCVBNM,./", "|       <>?"]
    ],
    qwertz: [
      [10, "1234567890ß´", "!\"§$%&/()=?`"],
      [24, "QWERTZUIOPÜ+", "           *"],
      [38, "ASDFGHJKLÖÄ", "           "],
      [49, "^", "°"],
      [51, "#YXCVBNM,.-", "'       ;:_"]
    ],
    azerty: [
      [10, "&é\"'(-è_çà)=", "1234567890°+"],
      [24, "AZERTYUIOP^$", "          ¨£"],
      [38, "QSDFGHJKLMù", "          %"],
      [49, "²", " "],
      [51, "*WXCVBN,;:!", "µ      ?./§"]
    ]
  };
  var rows = rowsByFamily[family];
  var list = Array.isArray(codes) ? codes : [];
  var shifted = list.indexOf(50) >= 0 || list.indexOf(62) >= 0;
  for (var i = 0; i < list.length; i++)
    addCodeLabels(result, list[i], special, rows, shifted);
  return result;
}

if (typeof module !== "undefined")
  module.exports = { luaString, pollExpression, genExpression, stopExpression, lockExpression, layoutFamily, isAltGrKeymap, parseMainKeyboard, parseActiveKeymap, labelsForCodes };
