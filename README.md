---
kind: process
status: active
last_verified: 2026-12-07
---

# Cheat sheet

A docked panel that shows keyboard shortcuts for the focused window, and the desktop bindings beside them. The panel draws the list. It does not decide which app is focused.

- **Manual & guides:** [Omarchy Cheatsheet Manual](https://ntwest.github.io/omarchy-cheatsheet/) (install, [making the keyboard on Omarchy even better](https://ntwest.github.io/omarchy-cheatsheet/keyboard.html), [custom Herdr keyboard-control patches](https://ntwest.github.io/omarchy-cheatsheet/herdr.html), and [multi-window pane tracking](https://ntwest.github.io/omarchy-cheatsheet/configure.html#herdr-tracking)).

The plugin id is `ntw.cheatsheet`. The shell loads `Panel.qml` as a panel.

![Omarchy Manual open above the docked bottom Omarchy Cheatsheet panel showing web app shortcuts and Key Reference](preview.png)

## What the panel shows

The panel is its own layer. It starts on the bottom edge. The position shortcut cycles through right, top, left, and bottom. The side rails run the full height and default to 13% of the screen width (clamped to `240–420 px` automatically, with manual `Narrow` down to `210 px` and `Widen` up to `640 px`). Top and bottom are full width and take about a quarter of the screen height. The widen, narrow, and reset shortcuts (`=`, `-`, and `0`) resize width on the left and right edges, and resize height on the top and bottom edges. Separate size preferences for left/right and top/bottom are saved in `$XDG_STATE_HOME/omarchy/cheatsheet-prefs.json` (defaulting to `~/.local/state/omarchy/cheatsheet-prefs.json`). Hyprland retiles around the strip.

The card follows Hyprland's outer gaps and border width. A border of zero hides the line. Until those values are read, the card uses 10 px gaps and a 2 px border.

Nested app tabs follow the shortcut helper’s order and wrap three per row. Desktop, Window, Apps, and System share a row below them, or two rows when the names do not fit. Tab positions stay put when you select a tab. Left-click the status line (`appContextBox`) to move to the next tab. Click a tab to select it. The choice is remembered for that window, and for each pane id the helper reports, until the shell exits.

On global tabs (Desktop, Window, Apps, and System), the status line stays blank unless no bindings are found. An app tab shows whether the helper identified a web app (`Web app · <host>`), a program in a terminal (`In terminal · <name>`), or a desktop `Application`, alongside a `Docs` link when available. A lookup still in progress says "Looking up shortcuts…". A layer with nothing stored says "No shortcuts yet — press `<key>` to look up" when `Cheat sheet: update app keys` is bound, or "No shortcuts stored yet" otherwise.

The rail lists each section down the page. Top and bottom start a new column at each section, flow left to right, and start another page when the next column does not fit. Section titles and actions stay whole. They wrap only when the column is narrower than the text.

The Key reference box names the key glyphs. The Cheatsheet Guide box below it shows the shortcuts for the next tab, changing position, paging, closing, and choosing all chords or the most common chord, and grouping or ungrouping options. On top and bottom, both boxes fit their contents. Each shortcut section has one outline across its columns on each page.

The two boxes scroll with the shortcut list and toggle independently: Key reference starts on, while Cheatsheet Guide starts closed with a compact Show Cheatsheet Guide line (and a Manual link) until you click it or press `Super+Ctrl+Alt+I`. `Super+Ctrl+Alt+Shift+I` hides or shows Key reference.

The standalone panel highlights held keys by default while the app keeps keyboard focus. Click Stop Highlighting in Cheatsheet Guide or use its shortcut to turn highlighting off. Highlighting pauses when the panel closes. It uses Hyprland 0.56 or later and adapts held-key letters and punctuation to QWERTY, QWERTZ, AZERTY, and ISO/AltGr layouts.

## Where the rows come from

This plugin is self-contained and bundles its own `shortcuts.py` helper, deterministic Linux shortcut extractor (`shortcut_extractor.py`), and `library/` of verified shortcuts for Omarchy's default GUI, TUI, and web apps (derived from [funcoder/omarchy-app-shortcuts](https://github.com/funcoder/omarchy-app-shortcuts); see [Third-Party Notices](THIRD_PARTY_NOTICES.md)). While the sheet is on screen it runs `shortcuts.py current`, which identifies the focused window—including web apps by site or programs inside a terminal/multiplexer—and returns stored shortcuts plus Hyprland bindings.

For apps not in `library/`, the panel never runs background lookups automatically. Press `Super+Ctrl+Alt+U` (or click **Update App Keys** in Cheatsheet Guide) to launch an interactive `omarchy-agent-prompt` session pre-loaded with deterministic local evidence from `shortcut_extractor.py` (Qt/QML, GTK `.ui`/`.gresource`, KXMLGUI, config files, package docs, man pages, `--help`). Press `Super+Ctrl+Alt+Shift+U` (or click **Customize with Agent**) to customize your personal shortcut overrides or preferences with the agent. Existing user-checked overrides in `~/.local/share/funcoder-app-shortcuts/shortcuts/` are still read automatically if not yet migrated to `~/.local/share/omarchy-cheatsheet/shortcuts/`.

Validate any custom or bundled shortcut file with `python3 scripts/check-shortcuts.py <path>`. Agent skills for researching unknown apps and resolving nested layers live in `skills/`.

One app plus those bindings is enough. The sheet then shows that app above the four global tabs. If the helper returns several layers, each layer becomes a tab, in the order given. This plugin does not reorder them, and it does not invent a terminal or multiplexer tab.

Right-click the status line (`appContextBox`) on an app tab that is not already pending to ask the helper for a fresh lookup (`relookup`). Global tabs, pending lookups, and `bundled` or `user` tabs ignore the right-click (use **Update App Keys** to run an interactive update on any app tab). The sheet polls `shortcuts.py current` until the helper stops marking that app as pending. The helper has 15 seconds to answer.

Herdr is optional. If its socket is present, focus changes inside Herdr schedule another read, because they do not change the Wayland window. A snapshot of the focused pane is requested only when a returned layer is the Herdr program in a terminal. A missing socket does not block the panel.

Stock Herdr can supply the server’s focused pane. When several TUI clients share that server and a Herdr tab is selected, the sheet offers a themed link to [Seeing the wrong app from herdr?](docs/herdr-pane.md). The guide explains how Omarchy launches Herdr (`omarchy-launch-terminal-herdr` and `SUPER + CTRL + RETURN`) and includes a one-command toggle to switch to per-window tracking and restore back to stock Omarchy.

## Install

Install this plugin, then add key bindings.

```bash
omarchy plugin add https://github.com/ntwest/omarchy-cheatsheet.git --enable
```

The bundled `shortcuts.py` already includes multi-layer terminal, multiplexer, and Herdr pane detection. On stock Omarchy, `SUPER + CTRL + RETURN` and `/usr/share/omarchy/applications/Herdr.desktop` launch Herdr via `omarchy-launch-terminal-herdr`. If you open multiple Herdr terminal windows, switch to per-window tracking (or restore stock Omarchy) with:

```bash
python3 scripts/cheatsheet-setup.py herdr --apply   # switch Omarchy Herdr launcher & SUPER+CTRL+RETURN to cheatsheet-herdr
python3 scripts/cheatsheet-setup.py herdr --restore # restore stock Omarchy Herdr launcher & binding
```

See [Seeing the wrong app from herdr?](docs/herdr-pane.md) for details (including `CHEATSHEET_HERDR_BIN` if you keep multiple Herdr builds).

A plugin cannot add Hyprland bindings, so add them to `~/.config/hypr/bindings.lua`. Only the first line is needed. The rest match the key hints in the sheet:

```lua
o.bind("SUPER + CTRL + ALT + K", "Cheat sheet", "omarchy-shell shell toggle ntw.cheatsheet '{}'")
o.bind("SUPER + CTRL + ALT + TAB", "Cheat sheet: next tab", "omarchy-shell shell call ntw.cheatsheet switchTab '{}'")
o.bind("SUPER + CTRL + ALT + SHIFT + TAB", "Cheat sheet: previous tab", "omarchy-shell shell call ntw.cheatsheet previousTab '{}'")
o.bind("SUPER + CTRL + ALT + PAGE_UP", "Cheat sheet: page up", "omarchy-shell shell call ntw.cheatsheet pageUp '{}'")
o.bind("SUPER + CTRL + ALT + PAGE_DOWN", "Cheat sheet: page down", "omarchy-shell shell call ntw.cheatsheet pageDown '{}'")
o.bind("SUPER + CTRL + ALT + L", "Cheat sheet: cycle edge", "omarchy-shell shell call ntw.cheatsheet cycleEdge '{}'")
o.bind("SUPER + CTRL + ALT + equal", "Cheat sheet: widen", "omarchy-shell shell call ntw.cheatsheet widen '{}'")
o.bind("SUPER + CTRL + ALT + minus", "Cheat sheet: narrow", "omarchy-shell shell call ntw.cheatsheet narrow '{}'")
o.bind("SUPER + CTRL + ALT + 0", "Cheat sheet: reset size", "omarchy-shell shell call ntw.cheatsheet resetSize '{}'")
o.bind("SUPER + CTRL + ALT + O", "Cheat sheet: all chords", "omarchy-shell shell call ntw.cheatsheet toggleAllChords '{}'")
o.bind("SUPER + CTRL + ALT + G", "Cheat sheet: group options", "omarchy-shell shell call ntw.cheatsheet toggleGrouping '{}'")
o.bind("SUPER + CTRL + ALT + H", "Cheat sheet: highlight keys", "omarchy-shell shell call ntw.cheatsheet toggleKeyHighlights '{}'")
o.bind("SUPER + CTRL + ALT + I", "Cheat sheet: show or hide guide", "omarchy-shell shell call ntw.cheatsheet toggleHelp '{}'")
o.bind("SUPER + CTRL + ALT + SHIFT + I", "Cheat sheet: show or hide key reference", "omarchy-shell shell call ntw.cheatsheet toggleKeyReference '{}'")
o.bind("SUPER + CTRL + ALT + P", "Cheat sheet: toggle paging hints", "omarchy-shell shell call ntw.cheatsheet togglePagingHints '{}'")
o.bind("SUPER + CTRL + ALT + A", "Cheat sheet: keep tab", "omarchy-shell shell call ntw.cheatsheet toggleKeepTab '{}'")
o.bind("SUPER + CTRL + ALT + BACKSPACE", "Cheat sheet: toggle transparency", "omarchy-shell shell call ntw.cheatsheet toggleTransparency '{}'")
o.bind("SUPER + CTRL + ALT + U", "Cheat sheet: update app keys", "omarchy-shell shell call ntw.cheatsheet updateAppKeys '{}'")
o.bind("SUPER + CTRL + ALT + SHIFT + U", "Cheat sheet: customize with agent", "omarchy-shell shell call ntw.cheatsheet customizeWithAgent '{}'")
o.bind("SUPER + CTRL + ALT + SLASH", "Cheat sheet: search", "omarchy-shell shell call ntw.cheatsheet toggleSearch '{}'")
o.bind("SUPER + CTRL + ALT + SHIFT + SLASH", "Cheat sheet: open manual", "omarchy-shell shell call ntw.cheatsheet openManual '{}'")
o.bind("SUPER + CTRL + ALT + SHIFT + K", "Cheat sheet: configure", "omarchy-shell shell call ntw.cheatsheet configure '{}'")
```

Or launch the interactive setup menu (to install bindings, chord rebinds, Herdr tracking, or run diagnostics without copy-pasting):

```bash
omarchy-shell shell call ntw.cheatsheet configure '{}'
```

You can also click **Configure Cheatsheet** inside **Cheatsheet Guide** anytime, add **Cheatsheet Configuration** to the Omarchy app launcher with `./setup`, or run the setup helper directly:

```bash
./setup                                                  # add Cheatsheet Configuration to the app launcher
python3 scripts/cheatsheet-setup.py bindings --apply
python3 scripts/cheatsheet-setup.py patched-herdr --install  # optional: build patched Herdr v0.9.5
python3 scripts/cheatsheet-setup.py doctor
```

Update with `omarchy plugin update ntw.cheatsheet`. The plugin folder must pass `omarchy plugin validate`, so the repository holds no symlinks.

## Dependencies

- **Required:** `omarchy-shell` (Quickshell), `python3`, and `hyprctl` / Hyprland 0.56+ (for desktop bindings, window gaps/borders, and held-key highlighting).
- **Optional:** `herdr` (for live terminal multiplexer pane focus) and `omarchy-default-agent` (for grounded shortcut lookups on apps outside the bundled `library/`).
- **Development / tests:** `just`, `node`, `uv`, `lua`, `shellcheck`, `shfmt`, Qt 6 `qmllint`/`qmltestrunner`, `qs`, and `sway` (used by `tests/runtime.cjs` via `WLR_BACKENDS=headless` to run Quickshell Wayland tests completely off-screen).

## Dock and notifications

Because `ntw.cheatsheet` reserves a tiled strip (`ExclusionMode.Auto`) so Hyprland tiles windows around it:

- **Dock on the same edge:** Because `omarchy-dock` floats without an exclusive zone, Hyprland pushes it inward when `ntw.cheatsheet` is open on the same edge. Move the dock to another edge (`omarchy dock position left`), hide it (`omarchy dock visibility off`), or cycle the cheat sheet to another edge (`Super+Ctrl+Alt+L`).
- **Notifications:** `omarchy-notifications` overlays the top-right corner, so docking the cheat sheet on `left`, `top`, or `bottom` avoids overlap.

Optional `~/.config/hypr/bindings.lua` additions to toggle or move the Omarchy dock on the fly (or add them automatically with `python3 scripts/cheatsheet-setup.py bindings --include-dock --apply`):

```lua
o.bind("SUPER + CTRL + ALT + V", "Dock: toggle visibility", "bash -c 'case $(omarchy dock visibility) in hidden) omarchy dock visibility always ;; *) omarchy dock visibility hidden ;; esac'")
o.bind("SUPER + CTRL + ALT + J", "Dock: cycle position", "bash -c 'case $(omarchy dock position) in bottom) omarchy dock position left ;; left) omarchy dock position top ;; top) omarchy dock position right ;; *) omarchy dock position bottom ;; esac'")
```

## Remove

```bash
omarchy plugin remove ntw.cheatsheet
```

Optionally remove the `Cheat sheet` bindings from `~/.config/hypr/bindings.lua`, saved panel preferences in `~/.local/state/omarchy/cheatsheet-prefs.json`, and cached/user shortcut files in `~/.local/share/omarchy-cheatsheet/`.

### Install from a checkout for development

`./install.sh` links a checkout to `ntw.cheatsheet` in the plugins directory instead of cloning it. It refuses to link when the bundled `shortcuts.py` or `library/` is missing, and when the shell config does not already list the plugin id `ntw.cheatsheet`. Run it again with `--check` to confirm the link. Then run `omarchy restart shell` to reload the QML. The script does not restart the shell itself, and a restart closes the open panel.

## Search

Super+Ctrl+Alt+/ opens search, and so does Search Cheatsheet in the Cheatsheet Guide box. A field appears above the sheet and takes the keyboard. Results from every tab replace the current tab as you type, and each section title names its tab, such as "System › Monitors". The tabs are hidden while search is open.

A word such as `ctrl`, `super`, `alt`, `shift`, `tab`, or `esc`, a key glyph, or punctuation matches keys only. A single letter or digit also matches keys only when the query names a modifier or is that one character, so `super alt f` finds Super+Alt+F, while the `a` in "toggle transparency on a window" is text. All key words must fall in one chord. You can type a chord with plus signs, such as `super+f`. With a modifier in the query, key names such as `space`, `enter`, `home`, `pagedown`, or `pgdn` are key words too, so `super space` finds only chords with Super and Space. A bare key after " / " shares the first chord's modifiers, so `Ctrl + Shift + Z / X` holds Ctrl+Shift+X. Other words match the label, Omarchy's full action text, named keys such as Home or WheelUp, the section and subgroup names, and the search words. A word matches the start of a word, and a word of three or more letters also matches inside one.

Rows found through a whole key name, or whose label starts with a word, come first. Then come rows where a word starts another word, then matches inside a word, then matches only through section names or search words. A number matches whole words only, so `1` does not find 10. Sections are ordered by their best row, and the rows of one subgroup stay together. A section with only those last matches moves to the end, titled "Related". A row found through one of its keys shows every chord.

`ui/SearchWords.json` gives other words for every stock Omarchy binding, such as "maximize" for Full screen. An entry whose name ends in `*` covers a numbered family, such as `Switch to workspace *`. App actions are keyed by app key and action, joined by a vertical bar, such as `tui:yazi|Move cursor down`. Put your own words in `SearchWords.local.json` at the plugin root (`<plugin>/SearchWords.local.json`), in the same shape. Git ignores that file, and its words add to the shipped ones.

Up, Down, Page Up, and Page Down scroll the results. Esc closes search and clears the field. Super+Ctrl+Alt+/ also closes it, and so does closing the sheet. The panel holds the keyboard only while search is open. If the keyboard ever stays with the panel, Super+Ctrl+Alt+K closes the sheet, and `omarchy restart shell` from another terminal or TTY resets it.

## Keys

The panel displays simultaneous modifiers in Super, Ctrl, Alt, Shift order before the key. Prefix sequences keep their written order.

For rows marked `equivalentKeys: true`, the first shortcut stays first. The panel sorts its fallbacks by special keys, then punctuation and mouse buttons, then digits and letters in case-insensitive ASCII order. Function keys sort by number.

This plugin does not create Hyprland bindings. The hints look up these action descriptions in the helper's Hyprland list. If you bind the same description, the hint follows your keys. Seven core actions show a built-in fallback keycap when unbound; all other Cheatsheet Guide actions (`previous tab`, `page up`, `page down`, `widen`, `narrow`, `reset size`, `toggle paging hints`, `show or hide key reference`, `search`, `keep tab`, `toggle transparency`, `update app keys`, `customize with agent`, `open manual`, and `configure`) have no fallback keycap and display their live shortcut once bound in Hyprland.

| Action | Built-in fallback |
| --- | --- |
| Cheat sheet | `SUPER CTRL ALT + K` |
| Cheat sheet: next tab | `SUPER CTRL ALT + TAB` |
| Cheat sheet: cycle edge | `SUPER CTRL ALT + L` |
| Cheat sheet: all chords | `SUPER CTRL ALT + O` |
| Cheat sheet: group options | `SUPER CTRL ALT + G` |
| Cheat sheet: highlight keys | `SUPER CTRL ALT + H` |
| Cheat sheet: show or hide guide | `SUPER CTRL ALT + I` |

The clickable “more below” and “more above” hints show the available paging direction. Use the paging hint toggle in Cheatsheet Guide to hide or restore them.

Page down and page up move the rail by most of its height, and move the top or bottom sheet by one full page.

## Desktop rows

Desktop shows focus, groups, workspaces, window layout, notifications and reminders, and bar, dock, menus and look. Window shows controls for the focused window (state, then where it goes) and Window size. Apps shows capture and tools such as Screenshot, Transcode, Share, and Emojis, launchers, dictation, universal keys, and shortcut help. System shows monitors and zoom and hardware controls such as Bluetooth, networking, audio, and power. The cheat sheet's own bindings appear only in its Cheatsheet Guide box. Anything no rule matches goes to Other on Desktop. Empty groups are omitted.

The list starts collapsed. A complete family that shares one modifier prefix becomes one row, such as a digit range or a set of arrows. Move-window-to-monitor and move-workspace-to-monitor use one keycap whose arrows are left, right, up, then down. Scale down and scale up stay two rows, with scale down first, because those chords do not share one prefix. Ungroup Options shows every original action on its own row again. Show Most Common Chord, the default, shows one chord for an action that has several: it skips two-step chords, then mouse wheel bindings, then bare letter keys, and otherwise keeps the first. An action named as a pair, such as "Previous / next slide", keeps one key per action. Show All Chords shows every chord. Names that start with `XF86` stay visible unless the running service turns that filter on.

## Check

`just ci` and `just check` run the native tests, Agent Practice Docs and Sprawl. The full gate needs both `agent-practice-docs` and `agent-practice-sprawl` on PATH. `just test` runs `./verify.sh` for the Node logic tests, Python unit tests (`tests/cheatsheet-herdr.test.py`, `tests/test_*.py`), bundled library validation (`scripts/check-shortcuts.py library`), offscreen QML, installer, and whitespace checks. `just test-desktop` adds the Quickshell tests, which need `qs` and the Omarchy shell; `tests/runtime.cjs` automatically uses a headless `sway` compositor when `sway` is installed so it stays off-screen (set `CHEATSHEET_RUNTIME_USE_LIVE=1` to force the live session, or run inside `gui-sandbox` as [EXTRACTION.md](EXTRACTION.md#work-in-this-checkout) describes).

Use `just test-node tests/key-labels.test.cjs` for a focused Node test run. A test checks that every stock Omarchy binding has search words. After an Omarchy update, run `scripts/stock-bindings > tests/fixtures/omarchy-default-bindings.json` and add words for any new binding it lists. `just install` runs the installer and `just install --check` verifies the installed link.

`just test-qml` runs offscreen Qt tests and accepts Qt Test options and selectors. `just test-lua` checks held-key timing. Run `just eslint` for JavaScript or pass specific files and options. Lint Qt files with `just qmllint` and shell scripts with `just shellcheck` or `just shfmt`, passing the tool's options and file paths.

To put test temporary files on the local SSD, add `BUILD_SCRATCH_ROOT=/mnt/build-scratch`
to the Git-ignored `.env.just` and run `just test`. Each run locks its own private directory.
With `BUILD_SCRATCH_ROOT` unset, tests use the usual temporary directory.
`just clean` removes this project's unlocked scratch runs.

For the next layout check, see the [panel roadmap](ROADMAP.md). For installation history and rollback, see the [extraction and recovery guide](EXTRACTION.md).

## Architecture and decisions

- [Architecture overview](docs/architecture.md) — module boundaries, runtime data flow, storage paths, external interfaces, and [C4 / sequence diagrams](docs/diagrams/README.md).
- [Customizing hotkeys for Omarchy, Herdr, and agents](docs/customizing-hotkeys.md) — defaults-first behavior, `scripts/cheatsheet-setup.py`, and the layered `SUPER` / `Ctrl + Alt` / `Ctrl + Space` modifier pattern.
- [Publishing to the Omarchy Plugin Marketplace](docs/marketplace-release.md) — submission workflow, security/Polkit boundary, and pre-release checklist.
- Architecture Decision Records:
  - [0001: Self-contained helper and library](docs/decisions/0001-self-contained-helper-and-library.md)
  - [0002: Omarchy default agent and grounded lookup](docs/decisions/0002-omarchy-default-agent-and-grounded-lookup.md)
  - [0003: Orientation-aware sizing and sticky tabs](docs/decisions/0003-orientation-aware-sizing-and-sticky-tabs.md)
