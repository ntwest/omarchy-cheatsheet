---
kind: process
status: active
last_verified: 2026-12-08
---

# Keyboard Cheatsheet

![Super K — Keyboard Cheatsheet](site/assets/logo-dark.svg)

Omarchy Cheatsheet is a docked Omarchy shell panel that shows keyboard shortcuts for the focused window beside your desktop bindings. The panel draws the list and does not decide which app is focused.

- **Manual & guides:** [Omarchy Cheatsheet Manual](https://ntwest.github.io/omarchy-cheatsheet/) covers install, [making the keyboard on Omarchy even better](https://ntwest.github.io/omarchy-cheatsheet/keyboard.html), [custom Herdr keyboard-control patches](https://ntwest.github.io/omarchy-cheatsheet/herdr.html), and [multi-window pane tracking](https://ntwest.github.io/omarchy-cheatsheet/configure.html#herdr-tracking).

The plugin id is `ntw.cheatsheet`. The shell loads `Panel.qml` as a panel.

![Omarchy Manual open above the docked bottom Omarchy Cheatsheet panel showing web app shortcuts and Key Reference](preview.png)

## What the panel shows

The panel docks to a screen edge on its own layer, starting on the bottom edge, and Hyprland retiles windows around it. The position shortcut cycles through right, top, left, and bottom. On multi-monitor setups, the panel stays pinned to one monitor by default; press `SUPER + CTRL + ALT + SHIFT + L` (`cycleMonitor`) to move and pin it to the next display, or enable **Follow Focused Monitor** in Configure.

- **Edge sizing:** Side rails run the full screen height and default to 13% of screen width, clamped automatically to `240–420 px`. Manual `Narrow` reaches `210 px`, and `Widen` reaches `640 px`. Top and bottom edges span the full width and take about a quarter of the screen height.
- **Resizing and saved preferences:** The widen, narrow, and reset shortcuts (`=`, `-`, and `0`) resize width on left and right edges, and resize height on top and bottom edges. Separate size preferences for left/right and top/bottom are saved in `$XDG_STATE_HOME/omarchy/cheatsheet-prefs.json`, defaulting to `~/.local/state/omarchy/cheatsheet-prefs.json`.
- **Card chrome:** The card matches Hyprland's outer gaps and border width. A border of zero hides the line. Until those values are read, the card uses 10 px gaps and a 2 px border.

Nested app tabs follow the shortcut helper's order and wrap three per row. Desktop, Window, Apps, and System share a row below them, or two rows when the names do not fit. Tab positions stay fixed when you select a tab. Click a tab to select it, or left-click the status line (`appContextBox`) to move to the next tab. The panel remembers your choice for that window, and for each pane id the helper reports, until the shell exits.

The status line reports what the helper found for the active tab:

- **Global tabs:** Desktop, Window, Apps, and System leave the status line blank unless no bindings are found.
- **App tabs:** Show `Web app · <host>`, `In terminal · <name>`, or desktop `Application`, alongside a `Docs` link when available.
- **Pending and empty states:** A lookup in progress says "Looking up shortcuts…". An empty layer says "No shortcuts yet — press `<key>` to look up" when `Cheat sheet: update app keys` is bound, or "No shortcuts stored yet" otherwise.

Side rails list each section down the page. Top and bottom edges start a new column at each section, flow left to right, and start another page when the next column does not fit. Section titles and actions stay whole and wrap only when a column is narrower than the text. Each shortcut section has one outline across its columns on each page.

Two reference boxes scroll with the shortcut list and toggle independently. On top and bottom edges, both boxes fit their contents.

- **Key reference:** Names the key glyphs. It starts open; press `Super+Ctrl+Alt+Shift+I` to hide or show it.
- **Cheatsheet Guide:** Lists shortcuts for next tab, changing position, paging, closing, choosing all chords or the most common chord, and grouping or ungrouping options. It starts closed as a compact Show Cheatsheet Guide line with a Manual link; click it or press `Super+Ctrl+Alt+I` to open it.

The standalone panel highlights held keys by default while the app keeps keyboard focus. Click Stop Highlighting in Cheatsheet Guide or use its shortcut to turn highlighting off; highlighting also pauses when the panel closes. It requires Hyprland 0.56 or later and adapts held-key letters and punctuation to QWERTY, QWERTZ, AZERTY, and ISO/AltGr layouts.

## Where the rows come from

The plugin is self-contained and reads shortcuts from its bundled `shortcuts.py` helper, `shortcut_extractor.py`, and `library/`. The `library/` folder holds verified shortcuts for Omarchy's default GUI, TUI, and web apps, derived from [funcoder/omarchy-app-shortcuts](https://github.com/funcoder/omarchy-app-shortcuts); see [Third-Party Notices](THIRD_PARTY_NOTICES.md).

While the sheet is on screen, it runs `shortcuts.py current`. That command identifies the focused window, including web apps by site and programs inside a terminal or multiplexer, and returns stored shortcuts plus Hyprland bindings.

For apps outside `library/`, the panel never runs background lookups automatically:

- **Look up an unknown app:** Press `Super+Ctrl+Alt+U` or click **Update App Keys** in Cheatsheet Guide. This launches an interactive `omarchy-agent-prompt` session pre-loaded with deterministic local evidence from `shortcut_extractor.py`: Qt/QML, GTK `.ui`/`.gresource`, KXMLGUI, config files, package docs, man pages, and `--help`.
- **Customize overrides:** Press `Super+Ctrl+Alt+Shift+U` or click **Customize with Agent** to edit your personal shortcut overrides or preferences with the agent.
- **Legacy overrides:** Existing user-checked overrides in `~/.local/share/funcoder-app-shortcuts/shortcuts/` are still read automatically if not yet migrated to `~/.local/share/omarchy-cheatsheet/shortcuts/`.

Validate any custom or bundled shortcut file with `python3 scripts/check-shortcuts.py <path>`. Agent skills for researching unknown apps and resolving nested layers live in `skills/`.

One app plus Hyprland bindings is enough to populate the sheet, placing that app above the four global tabs. When the helper returns several layers, each layer becomes a tab in the order given. This plugin does not reorder layers and does not invent a terminal or multiplexer tab.

Right-click the status line (`appContextBox`) on an idle app tab to ask the helper for a fresh lookup (`relookup`). Global tabs, pending lookups, and `bundled` or `user` tabs ignore right-clicks; use **Update App Keys** to run an interactive update on any app tab. The sheet polls `shortcuts.py current` until the helper stops marking that app as pending, with a 15-second timeout.

Herdr is optional, and a missing socket does not block the panel. When Herdr's socket is present, focus changes inside Herdr schedule another read because they do not change the Wayland window. The panel requests a focused-pane snapshot only when a returned layer is the Herdr program in a terminal.

Stock Herdr supplies the server's focused pane. When several TUI clients share that server and a Herdr tab is selected, the sheet offers a themed link to [Seeing the wrong app from herdr?](docs/herdr-pane.md). That guide explains how Omarchy launches Herdr through `omarchy-launch-terminal-herdr` and `SUPER + CTRL + RETURN`, and includes a one-command toggle to switch to per-window tracking and restore back to stock Omarchy.

## Install

Install the plugin with `omarchy plugin add`, then add your Hyprland key bindings.

```bash
omarchy plugin add https://github.com/ntwest/omarchy-cheatsheet.git --enable
```

The bundled `shortcuts.py` includes multi-layer terminal, multiplexer, and Herdr pane detection. On stock Omarchy, `SUPER + CTRL + RETURN` and `/usr/share/omarchy/applications/Herdr.desktop` launch Herdr through `omarchy-launch-terminal-herdr`. If you open multiple Herdr terminal windows, switch to per-window tracking or restore stock Omarchy with:

```bash
python3 scripts/cheatsheet-setup.py herdr --apply   # switch Omarchy Herdr launcher & SUPER+CTRL+RETURN to cheatsheet-herdr
python3 scripts/cheatsheet-setup.py herdr --restore # restore stock Omarchy Herdr launcher & binding
```

See [Seeing the wrong app from herdr?](docs/herdr-pane.md) for details, including `CHEATSHEET_HERDR_BIN` if you keep multiple Herdr builds.

A plugin cannot add Hyprland bindings, so add them to `~/.config/hypr/bindings.lua`. Only the first line is required; the rest match the key hints in the sheet:

```lua
o.bind("SUPER + CTRL + ALT + K", "Cheat sheet", "omarchy-shell shell toggle ntw.cheatsheet '{}'")
o.bind("SUPER + CTRL + ALT + TAB", "Cheat sheet: next tab", "omarchy-shell shell call ntw.cheatsheet switchTab '{}'")
o.bind("SUPER + CTRL + ALT + SHIFT + TAB", "Cheat sheet: previous tab", "omarchy-shell shell call ntw.cheatsheet previousTab '{}'")
o.bind("SUPER + CTRL + ALT + PAGE_UP", "Cheat sheet: page up", "omarchy-shell shell call ntw.cheatsheet pageUp '{}'")
o.bind("SUPER + CTRL + ALT + PAGE_DOWN", "Cheat sheet: page down", "omarchy-shell shell call ntw.cheatsheet pageDown '{}'")
o.bind("SUPER + CTRL + ALT + L", "Cheat sheet: cycle edge", "omarchy-shell shell call ntw.cheatsheet cycleEdge '{}'")
o.bind("SUPER + CTRL + ALT + SHIFT + L", "Cheat sheet: next monitor", "omarchy-shell shell call ntw.cheatsheet cycleMonitor '{}'")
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

To install bindings, chord rebinds, Herdr tracking, or diagnostics without copy-pasting, launch the interactive setup menu:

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

Update the plugin with `omarchy plugin update ntw.cheatsheet`. The plugin folder must pass `omarchy plugin validate`, so this repository holds no symlinks.

## Dependencies

Running the panel requires Omarchy Shell, Python 3, and Hyprland 0.56 or later.

- **Required:** `omarchy-shell` with Quickshell, `python3`, and `hyprctl` / Hyprland 0.56+ for desktop bindings, window gaps and borders, and held-key highlighting.
- **Optional:** `herdr` for live terminal multiplexer pane focus, and `omarchy-default-agent` for grounded shortcut lookups on apps outside the bundled `library/`.
- **Development and tests:** `just`, `node`, `uv`, `lua`, `shellcheck`, `shfmt`, Qt 6 `qmllint`/`qmltestrunner`, `qs`, and `sway`. `tests/runtime.cjs` uses `sway` with `WLR_BACKENDS=headless` to run Quickshell Wayland tests completely off-screen.

## Dock and notifications

`ntw.cheatsheet` reserves a tiled strip using `ExclusionMode.Auto` so Hyprland tiles windows around it.

- **Dock on the same edge:** `omarchy-dock` floats without an exclusive zone, so Hyprland pushes it inward when `ntw.cheatsheet` opens on the same edge. Move the dock to another edge with `omarchy dock position left`, hide it with `omarchy dock visibility off`, or cycle the cheat sheet to another edge with `Super+Ctrl+Alt+L`.
- **Notifications:** `omarchy-notifications` overlays the top-right corner, so docking the cheat sheet on `left`, `top`, or `bottom` avoids overlap.

You can add optional `~/.config/hypr/bindings.lua` bindings to toggle or move the Omarchy dock on the fly, or install them automatically with `python3 scripts/cheatsheet-setup.py bindings --include-dock --apply`:

```lua
o.bind("SUPER + CTRL + ALT + V", "Dock: toggle visibility", "bash -c 'case $(omarchy dock visibility) in hidden) omarchy dock visibility always ;; *) omarchy dock visibility hidden ;; esac'")
o.bind("SUPER + CTRL + ALT + J", "Dock: cycle position", "bash -c 'case $(omarchy dock position) in bottom) omarchy dock position left ;; left) omarchy dock position top ;; top) omarchy dock position right ;; *) omarchy dock position bottom ;; esac'")
```

## Remove

Remove the plugin with `omarchy plugin remove`:

```bash
omarchy plugin remove ntw.cheatsheet
```

Optionally remove the `Cheat sheet` bindings from `~/.config/hypr/bindings.lua`, saved panel preferences in `~/.local/state/omarchy/cheatsheet-prefs.json`, and cached or user shortcut files in `~/.local/share/omarchy-cheatsheet/`.

### Install from a checkout for development

`./install.sh` links a local checkout to `ntw.cheatsheet` in the plugins directory instead of cloning it. It refuses to link when the bundled `shortcuts.py` or `library/` is missing, or when the shell config does not already list the plugin id `ntw.cheatsheet`.

Run `./install.sh --check` to confirm the link, then run `omarchy restart shell` to reload the QML. The script does not restart the shell itself, and a restart closes the open panel.

## Search

Press `Super+Ctrl+Alt+/` or click Search Cheatsheet in Cheatsheet Guide to search across every tab. A field opens above the sheet, takes keyboard focus, hides the tab bar, and replaces the current tab with matching results as you type. Each section title names its tab, such as "System › Monitors".

Key queries match chords directly:

- Words such as `ctrl`, `super`, `alt`, `shift`, `tab`, or `esc`, key glyphs, and punctuation match keys only.
- A single letter or digit matches keys only when the query names a modifier or consists of that one character. For example, `super alt f` finds Super+Alt+F, while the `a` in "toggle transparency on a window" matches text.
- All key words must appear in one chord. You can write a chord with plus signs, such as `super+f`.
- With a modifier in the query, key names such as `space`, `enter`, `home`, `pagedown`, or `pgdn` act as key words too, so `super space` finds only chords with Super and Space.
- A bare key after " / " shares the first chord's modifiers, so `Ctrl + Shift + Z / X` matches Ctrl+Shift+X.

All other words match the label, Omarchy's full action text, named keys such as Home or WheelUp, section and subgroup names, and custom search words. Any word matches the start of a word, and a word of three or more letters also matches inside a word. Numbers match whole words only, so `1` does not find 10.

Results rank from strongest to weakest match:

1. Whole key name, or a label starting with a query word.
2. Another word starting with a query word.
3. Matches inside a word.
4. Matches only in section names or search words.

Sections sort by their best row, and rows of one subgroup stay together. A section with only section-name or search-word matches moves to the end, titled "Related". A row matched through one of its keys shows every chord.

`ui/SearchWords.json` adds synonyms for every stock Omarchy binding, such as "maximize" for Full screen. An entry ending in `*` covers a numbered family, such as `Switch to workspace *`. App actions use the app key and action joined by a vertical bar, such as `tui:yazi|Move cursor down`. Put your own words in `SearchWords.local.json` at the plugin root (`<plugin>/SearchWords.local.json`) in the same shape. Git ignores that file, and its words add to the shipped ones.

Use Up, Down, Page Up, and Page Down to scroll results. Press Esc, press `Super+Ctrl+Alt+/`, or close the sheet to close search and clear the field. The panel holds the keyboard only while search is open. If the keyboard ever stays with the panel, `Super+Ctrl+Alt+K` closes the sheet, and `omarchy restart shell` from another terminal or TTY resets it.

## Keys

The panel displays simultaneous modifiers in Super, Ctrl, Alt, Shift order before the key. Prefix sequences keep their written order.

For rows marked `equivalentKeys: true`, the first shortcut stays first. The panel sorts fallbacks by special keys, then punctuation and mouse buttons, then digits and letters in case-insensitive ASCII order. Function keys sort by number.

This plugin does not create Hyprland bindings. Hints look up their action descriptions in the helper's Hyprland list, so binding the same description makes the hint follow your keys. Seven core actions show a built-in fallback keycap when unbound. All other Cheatsheet Guide actions (`previous tab`, `page up`, `page down`, `widen`, `narrow`, `reset size`, `toggle paging hints`, `show or hide key reference`, `search`, `keep tab`, `toggle transparency`, `update app keys`, `customize with agent`, `open manual`, and `configure`) have no fallback keycap and display their live shortcut once bound in Hyprland.

| Action | Built-in fallback |
| --- | --- |
| Cheat sheet | `SUPER CTRL ALT + K` |
| Cheat sheet: next tab | `SUPER CTRL ALT + TAB` |
| Cheat sheet: cycle edge | `SUPER CTRL ALT + L` |
| Cheat sheet: all chords | `SUPER CTRL ALT + O` |
| Cheat sheet: group options | `SUPER CTRL ALT + G` |
| Cheat sheet: highlight keys | `SUPER CTRL ALT + H` |
| Cheat sheet: show or hide guide | `SUPER CTRL ALT + I` |

Clickable "more below" and "more above" hints show the available paging direction. Use the paging hint toggle in Cheatsheet Guide to hide or restore them. Page down and page up move a side rail by most of its height, and move a top or bottom sheet by one full page.

## Desktop rows

Hyprland desktop bindings are grouped into four global tabs, with empty groups omitted and the cheat sheet's own bindings kept exclusively in Cheatsheet Guide:

- **Desktop:** Focus, groups, workspaces, window layout, notifications and reminders, and bar, dock, menus, and look. Any binding no rule matches goes to Other on Desktop.
- **Window:** Controls for the focused window, ordered by state then placement, plus Window size.
- **Apps:** Capture and tools such as Screenshot, Transcode, Share, and Emojis, plus launchers, dictation, universal keys, and shortcut help.
- **System:** Monitors, zoom, and hardware controls such as Bluetooth, networking, audio, and power.

The list starts collapsed. A complete family that shares one modifier prefix becomes one row, such as a digit range or a set of arrows. Move-window-to-monitor and move-workspace-to-monitor use one keycap whose arrows appear in left, right, up, then down order. Scale down and scale up stay two rows, with scale down first, because those chords do not share one prefix. **Ungroup Options** returns every original action to its own row.

**Show Most Common Chord** is the default and shows one chord for actions that have several. It skips two-step chords, then mouse wheel bindings, then bare letter keys, and otherwise keeps the first. An action named as a pair, such as "Previous / next slide", keeps one key per action. **Show All Chords** shows every chord. Names starting with `XF86` stay visible unless the running service turns that filter on.

## Check

Run `just ci` or `just check` for the full local gate, which runs native tests, Agent Practice Docs, and Sprawl. Both `agent-practice-docs` and `agent-practice-sprawl` must be on `PATH`.

- **Core test suite:** `just test` runs `./verify.sh` for Node logic tests, Python unit tests (`tests/cheatsheet-herdr.test.py` and `tests/test_*.py`), bundled library validation (`scripts/check-shortcuts.py library`), offscreen QML, installer, and whitespace checks.
- **Desktop integration tests:** `just test-desktop` adds Quickshell tests, which require `qs` and the Omarchy shell. `tests/runtime.cjs` automatically uses a headless `sway` compositor when `sway` is installed so tests stay off-screen. Set `CHEATSHEET_RUNTIME_USE_LIVE=1` to force the live session, or run inside `gui-sandbox` as described in [EXTRACTION.md](EXTRACTION.md#work-in-this-checkout).
- **Focused runs and linters:** Run `just test-node tests/key-labels.test.cjs` for a focused Node test, `just test-qml` for offscreen Qt tests with optional Qt Test flags or selectors, and `just test-lua` for held-key timing. Lint with `just eslint`, `just qmllint`, `just shellcheck`, or `just shfmt`, passing tool options and file paths as needed.
- **Stock search words:** A test verifies that every stock Omarchy binding has search words. After an Omarchy update, run `scripts/stock-bindings > tests/fixtures/omarchy-default-bindings.json` and add words for any new binding it lists.
- **Installer checks:** `just install` runs the installer, and `just install --check` verifies the installed link.

To put temporary test files on a local SSD, add `BUILD_SCRATCH_ROOT=/mnt/build-scratch` to the Git-ignored `.env.just` and run `just test`. Each run locks its own private directory. With `BUILD_SCRATCH_ROOT` unset, tests use the default temporary directory. `just clean` removes this project's unlocked scratch runs.

For the next layout check, see the [panel roadmap](ROADMAP.md). For installation history and rollback, see the [extraction and recovery guide](EXTRACTION.md).

## Architecture and decisions

- [Architecture overview](docs/architecture.md): module boundaries, runtime data flow, storage paths, external interfaces, and [C4 / sequence diagrams](docs/diagrams/README.md).
- [Customizing hotkeys for Omarchy, Herdr, and agents](docs/customizing-hotkeys.md): defaults-first behavior, `scripts/cheatsheet-setup.py`, and the layered `SUPER` / `Ctrl + Alt` / `Ctrl + Space` modifier pattern.
- [Publishing to the Omarchy Plugin Marketplace](docs/marketplace-release.md): submission workflow, security and Polkit boundary, and pre-release checklist.
- Architecture Decision Records:
  - [0001: Self-contained helper and library](docs/decisions/0001-self-contained-helper-and-library.md)
  - [0002: Omarchy default agent and grounded lookup](docs/decisions/0002-omarchy-default-agent-and-grounded-lookup.md)
  - [0003: Orientation-aware sizing and sticky tabs](docs/decisions/0003-orientation-aware-sizing-and-sticky-tabs.md)
