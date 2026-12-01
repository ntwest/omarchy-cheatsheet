---
kind: plan
status: implemented
last_verified: 2026-12-01
---

# Cheat sheet search plan

## Agent Index
- **Kind:** plan
- **Status:** implemented
- **Last verified:** 2026-12-01
- **Read when:** building search for the cheat sheet, or porting it to the shared
  `omarchy-shortcuts-sheet` plugin.
- **Search terms:** cheat sheet search, shortcut search, search words, keyboard focus,
  related matches, shareable plugin.

## Goal

Search finds a shortcut by what it does, its section, or its keys, across every tab at once. It
needs no model, no Python package, and no download, because the cheat sheet will be shared as an
Omarchy plugin. Plain matching finds the exact words. A shipped table of search words adds matches
for other words people use, such as "maximize" for Full screen.

## How the owner uses it

Super+Ctrl+Alt+/ opens search, and so does clicking "Search Cheatsheet" in the Cheatsheet commands
box. That key is free on omarchy-main, checked with `hyprctl binds` on 2026-12-01.
Super+Ctrl+Alt+F, the other obvious key, already toggles full screen desktop.

Once search is open:

1. A search field appears at the top of the sheet and takes the keyboard. Results update as the
   owner types.
2. Arrow keys and Page Up or Page Down scroll the results. No letter key is bound, because letters
   go into the field.
3. Esc closes search and clears the field. Super+Ctrl+Alt+/ also closes search. Closing the sheet
   always ends search.
4. When search closes, the keyboard goes back to the app.

## What search matches

Search covers each app layer of the focused window and the Desktop, Window, Apps, and System tabs.
Results are grouped by tab and section, and each group names its tab, for example
"System › Monitors".

The query is split into words. A row matches when every word matches, in any order, ignoring case.
Each word is one of two kinds:

- **Key words** match keys only, and match them exactly. These are modifier names such as `ctrl`,
  `super`, `alt`, and `shift`, named keys such as `tab` and `esc`, key glyphs such as `⌃`, and any
  single character. So the `f` in `super shift f` matches only the F key, never a label with an f
  in it.
- **Text words** match the display label, Omarchy's full action text, the section and subgroup
  names, named keys such as Home or WheelUp, and the search-words table. A text word matches the
  start of a word, so "trans" finds Transparency. A text word of three or more letters also
  matches inside a word.

"transparency" and "toggle transparency on a window" both find Transparency. "width" lists the
whole Adjust Width subgroup. `super shift f` finds that chord.

Search looks through every chord, including the ones the Most Common Chord view hides. The query
`wheel` is a text word that matches the named keys WheelUp and WheelDown, so it finds the scroll
rows. A row that matches only through a hidden chord shows all its chords.

Key matches filter rows but never lower their rank. This covers key words and text words that match
only a named key. Every other matching word gets a tier, and a row ranks by its weakest such word:

1. The word starts the display label.
2. The word starts another word of the label.
3. The word appears inside a label word.
4. The word matches only a section or subgroup name, or the search-words table.

A query of key matches only, such as `super shift f`, ranks every matching row as tier 1 and keeps
the sheet's order. Rows whose weakest tier is 4 show under an "Other matches" heading below the
rest. The matched text
is drawn in the accent color. Search does no fuzzy matching at first. The sheet holds a few hundred
rows, so plain matching stays fast and predictable.

## The search-words table

The table is `SearchWords.json` in the repository root. It maps an action to the words people use
for it. Desktop actions are keyed by Omarchy's full action text, the same text `DisplayLabels.js`
uses. App actions are keyed by the app key and the action text, joined by a vertical bar, such as
`tui:yazi|Move cursor down`.

```json
{
  "Full screen": ["maximize", "fullscreen"],
  "Pop window out (float & pin)": ["sticky", "always on top", "pin"],
  "Toggle top bar": ["hide bar", "waybar", "panel"],
  "Pseudo window": ["keep size", "pseudotile"]
}
```

The words are drafted once, with an LLM, for every Omarchy default binding and every app shortcut
file, then reviewed by hand. Only the reviewed JSON ships. Users can edit it or send changes.

Coverage of Omarchy's own bindings is enforced. The existing
[Desktop bindings fixture](../../tests/fixtures/desktop-bindings.json) includes the owner's personal
bindings, such as "Monitor back from Moonlight", so it cannot be the reference. A new fixture,
`tests/fixtures/omarchy-default-bindings.json`, holds only the stock bindings, read from
`/usr/share/omarchy/default/hypr/bindings/`. A test checks that each of them has an entry, so a new
Omarchy binding fails the test instead of silently missing search words. App coverage is best
effort, because app files change outside this repository. A second test lists the app actions in
[`shortcuts/`](../../shortcuts) that have no entry, as a report rather than a failure. A user's own
bindings get plain matching on their action text only. Search words for the owner's personal
bindings go in an optional local file, `SearchWords.local.json`, which is read when present and
never shipped.

## Why search uses no embedding model

An embedding model was considered and rejected for the shared plugin. Every user would need Python
packages, a download of about 100 MB, and a process started from a shell plugin. Some Omarchy
machines are small laptops, and any of those steps can fail on them.

Ollama is installed on omarchy-main behind the `ollama-gateway` service, but it does not fit either.
It has no embedding model installed, and the gateway shares the GPU, so a query could wait behind an
image render. An optional semantic mode that uses Ollama, off by default and falling back to plain
search, can come later.

## Architecture

Search is three pieces. `Search.js` is new and holds matching and ranking, with no QML, so Node
tests cover it and it can move to the shared plugin unchanged.
[`CheatSheet.qml`](../../CheatSheet.qml) holds the search state, the field, and the commands-box
entry, and swaps the current tab for result sections while search is open.
[`Panel.qml`](../../Panel.qml) switches keyboard focus and exposes the search commands to Hyprland.

### What Search.js takes and returns

`Search.js` matches on rows before they are merged, so every chord of a combined row can match.
`CheatSheet.qml` already holds this data: `hyprSections` has every desktop group with its tab, and
`layers` has each app's sections.

The input is a list of raw rows. Each row has `tab`, `section`, `subgroup`, `action`, `keys`, and,
for app rows, `appKey`. `CheatSheet.qml` fills `subgroup` from `DisplayLabels.js` before calling
search, because subgroup names come from display labels.

`Search.js` returns sections in the shape `hyprSections` already has: a `tab`, a `title`, and the
matching raw rows. Sections keep the sheet's tab and section order, and each title names its tab,
such as "System › Monitors". Rows whose weakest tier is 4 go into one final section titled "Other
matches". `CheatSheet.qml` passes these sections through the existing `buildSections` and
`displaySections`, so merging, labels, subgroups, and frames work as they do for tabs.

Tests check that a merged row still matches on each chord it merged, and that result sections keep
their subgroup frames.

`Search.js` keeps its own map of key words to glyphs. It needs only the row fields above, so a port
supplies rows in that shape. `DisplayLabels.js` supplies subgroup names before search runs, and
`ShortcutTransforms.js` displays the results. Neither is needed inside the matching itself.

### Keyboard focus is the main risk

The panel never takes the keyboard today. [`Panel.qml`](../../Panel.qml) sets
`WlrLayershell.keyboardFocus` to `WlrKeyboardFocus.None`, so the app keeps the keyboard and held-key
highlighting works. Search sets it to exclusive only while search is open.

If closing search failed to give the keyboard back, the app would be left without it. Four
safeguards cover that:

- Esc and the Super+Ctrl+Alt+/ binding both close search while it holds the keyboard. Hyprland
  handles its binds before the focused surface sees the key.
- Every way search ends resets focus to none: Esc, the binding, closing the sheet, and the panel
  being destroyed.
- Tests check that focus is none after each of those, including closing the sheet while search is
  open.
- If the keyboard is stuck anyway, Super+Ctrl+Alt+K closes the sheet, and `omarchy restart shell`
  from another terminal or TTY resets it.

## Tech Stack

Search uses only what the sheet already uses: Quickshell QML, plain JavaScript, and a JSON data
file. Tests use the Node test runner, `qmltestrunner`, and the runtime suite run inside
`gui-sandbox`. Search adds no Python, no model, and no new package.

## Global Constraints

- The shared plugin installs nothing beyond itself and downloads nothing.
- The shared plugin never edits a user's Hyprland config. It documents suggested bindings.
- Desktop tests run inside `gui-sandbox`, never in the owner's session.
- Keys follow Omarchy conventions: arrows move, Ctrl acts, no bare letter keys, and Super alone
  stays unbound.
- Every way search ends returns keyboard focus to none.

## Build steps

1. Add `Search.js` with the input and output described above. Node tests use the Desktop bindings
   fixture and the files in [`shortcuts/`](../../shortcuts). They cover:
   - key words and text words, including the single letter in `super shift f`;
   - the ranking of a key-only query;
   - a key word that also appears in a label;
   - `wheel` matching named keys;
   - word order, glyphs, hidden chords, and merged rows;
   - tiers for multi-word queries.
2. Add `SearchWords.json`, the optional `SearchWords.local.json`, the stock-bindings fixture, and
   the two coverage tests: enforced for stock Omarchy bindings, reported for app files.
3. In `CheatSheet.qml`, add the search state, the field, and the "Search
   Cheatsheet" entry in the Cheatsheet commands box. While search is open, show result sections
   instead of the current tab, through the existing rail and column views.
4. In `Panel.qml`, switch keyboard focus while searching, and add `toggleSearch` and `closeSearch`
   commands for the Hyprland binding.
5. Add the binding to the owner's `~/.config/hypr/bindings.lua` and its copy in
   `/mnt/work/projects/machine-configuration-omarchy-main/hypr/bindings.lua`. Add a "Cheat sheet:
   search" row to the binding table in [the README](../../README.md).
6. Add QML tests for opening, typing, Esc, and focus returning. Add two runtime tests. The
   commands-box entry opens search. Focus returns to none after each way search ends. Run the desktop tests inside
   `gui-sandbox`, as [the extraction notes](../../EXTRACTION.md) describe, never in the owner's
   session. Then check the result on screen in the sandbox before restarting the owner's shell.
7. When search ships, set this plan's status to implemented and replace the "Planned: search" entry
   in [the roadmap](../../ROADMAP.md) with a pointer to the README.

## Keep search ready to share

The shareable plugin lives in the separate `omarchy-shortcuts-sheet` repository, plugin id
`shortcuts.sheet`. That repository's panel is still a scaffold with no shortcut loader, so search is
built here first.

`Search.js` and `SearchWords.json` hold no personal content, because personal search words live in
`SearchWords.local.json`. They move to the shared plugin
unchanged, once that plugin can supply rows in the shape `Search.js` takes. Porting the rest of the
sheet is a separate step. That step moves personal labels, such as "Monitor back from Moonlight",
into a local overrides file, and replaces the edits to the owner's Hyprland config with documented
bindings.

## Choices made while building

The owner confirmed Super+Ctrl+Alt+/ and search across every tab on 2026-12-01. The [README](../../README.md#search) describes search as built. These choices differ from the plan above:

- A single letter or digit is a key word only when the query names a modifier or is that one character. The plan's own example, "toggle transparency on a window", needs the `a` to be text.
- There is no single "Other matches" section. A row that matches only through section names or search words ranks last in its own section. A section with nothing better moves to the end, titled "Related". One shared section would split a subgroup such as Adjust Width.
- Raw rows do not carry merged-row subgroup names such as Adjust Width. "width" reaches the expand and shrink rows through their search words instead.
- `Search.js` takes `compactKeys` as an argument instead of keeping its own glyph map, and each row also carries its display label.
- Search-word entries ending in `*` cover numbered families, because the stock files build workspace and group-window bindings in loops. `scripts/stock-bindings` writes the stock fixture.
- A section shows every chord when the query has a key word or a row was found through a key name, instead of tracking which hidden chord matched.
- After the final review, query words also split on "+", key names such as space or pagedown become key words when the query names a modifier, a bare key after " / " shares the first chord's prefix, sections sort by their best row, subgroups stay together, and a number matches whole words only.
- The tabs are hidden while search is open. `toggleSearch` also opens a closed sheet.
- Search is tested in the runtime suite with the real panel. The wide-guide test grew to 2400 px, because at 1920 px the commands box now wraps to a second line.
- This repository is now the shareable plugin, installed with `omarchy plugin add`, so the section on porting to `omarchy-shortcuts-sheet` no longer applies.
