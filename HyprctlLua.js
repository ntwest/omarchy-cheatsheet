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

function pollExpression(sourcePath) {
  return "(hl._ntwCheatSheetHeld and hl._ntwCheatSheetHeld.holdDelayMs " +
    "and hl._ntwCheatSheetHeld or dofile(" + luaString(sourcePath) + ")).poll()";
}

if (typeof module !== "undefined")
  module.exports = { luaString, pollExpression };
