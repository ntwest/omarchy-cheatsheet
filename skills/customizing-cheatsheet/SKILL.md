---
name: customizing-cheatsheet
description: >
  Use when the owner wants to customize their Omarchy cheat sheet: reordering
  sections or shortcuts, hiding rows they do not use, adding personal app or
  web-app shortcuts, or adjusting panel preferences and hotkeys without losing
  changes on plugin updates.
---

<!-- agent-practice-docs: ignore -->

# Customize Omarchy Cheatsheet

Help the user customize `ntw.cheatsheet` safely so plugin updates never overwrite their personal changes.

## Core rules

1. **Never edit bundled files in `~/.config/omarchy/plugins/ntw.cheatsheet/library/`.** Plugin updates overwrite `library/`.
2. **Write all app shortcut customizations to `~/.local/share/omarchy-cheatsheet/shortcuts/<file>.json`** with `"source": "user"` and `"checked": "<YYYY-MM-DD>"` (today's date). Filenames replace the colon in the app key with an underscore (for example, `tui:herdr` becomes `tui_herdr.json`, `app:foot` becomes `app_foot.json`, and `web:github.com` becomes `web_github.com.json`).
3. **Validate every edited shortcut file** before finishing:

   ```bash
   python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/check-shortcuts.py ~/.local/share/omarchy-cheatsheet/shortcuts/<file>.json
   ```

4. **Check live desktop bindings in Hyprland**, not JSON. The Desktop, Window, Apps, and System tabs read live from `omarchy menu keybindings --print`.

## Common customizations

### Reorder sections or hide shortcuts in an existing app

1. Find the app's key (`app:<class>`, `tui:<name>`, or `web:<host>`). Copy the bundled file to a personal override if one does not exist yet:

   ```bash
   python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py override <key>
   ```

2. Edit `~/.local/share/omarchy-cheatsheet/shortcuts/<file>.json`:
   - Reorder objects inside `"sections"` or `"shortcuts"` in the exact order the user wants.
   - Delete any shortcut rows or sections the user wants hidden.
   - Keep `"source": "user"` and a non-empty `"checked"` date string (`YYYY-MM-DD`).
   - Keep `"docsUrl"` (if present) so the tab's Docs link keeps working.
3. Validate with `check-shortcuts.py`. Changes appear immediately the next time the panel refreshes or switches focus.

### Add a new app, TUI, or web app

1. Extract real local shortcuts first instead of guessing:

   ```bash
   python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py override <key> --extract
   ```

2. Fill in only verified bindings from the extracted evidence, the app's config, or upstream documentation.
3. Validate with `check-shortcuts.py`.

### Change panel preferences or hotkeys

- **Panel preferences** (stored in `~/.local/state/omarchy/cheatsheet-prefs.json`):
  - **Cheatsheet Configuration** (`omarchy-shell shell call ntw.cheatsheet configure '{}'`) toggles `keepSelectedTab` (default `true`), `hideXf86Keys` (default `false`), `keyHoverTooltips` (default `false`), `followFocusedMonitor` (default `false`), and `showOnAllMonitors` (default `false`).
  - `transparent` (default `false`), `edge` (default `"bottom"`), `monitor` (pinned monitor name, default `""`), `followFocusedMonitor` (default `false`), `showOnAllMonitors` (default `false`), `edgesByMonitor` (per-monitor edge map), `railWidth`, and `horizontalHeight` are changed via panel hotkeys (`toggleTransparency`, `cycleEdge`, `cycleMonitor`, `toggleFollowFocusedMonitor`, `toggleShowOnAllMonitors`, `widen`, `narrow`, `resetSize`) or by editing `~/.local/state/omarchy/cheatsheet-prefs.json`.
- **Custom modifier prefix** (instead of `SUPER + CTRL + ALT`):

  ```bash
  python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py bindings --prefix "<PREFIX>" --dry-run
  python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py bindings --prefix "<PREFIX>" --apply && hyprctl reload
  ```

- **Final health check:**

  ```bash
  python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py doctor
  ```
