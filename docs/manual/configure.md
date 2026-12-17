---
kind: reference
status: active
last_verified: 2026-12-16
---

# Cheatsheet Configuration

> Web version: [https://ntwest.github.io/omarchy-cheatsheet/configure.html](https://ntwest.github.io/omarchy-cheatsheet/configure.html)

Run every setup task, diagnostic check, optional overlay, and panel toggle from the centered **Cheatsheet Configuration** menu. Each section below also includes the matching terminal command if you prefer the CLI.

## Menu Controls & Item Types

Open **Cheatsheet Configuration** anytime by pressing `❖` `Space` and typing `Cheatsheet`, pressing `❖` `⌃` `⌥` `⇧` `K`, or clicking **Configure Cheatsheet** in the panel guide.

![Centered Cheatsheet Configuration menu in the Solitude theme showing the search bar and all 15 items](../../site/assets/configure-menu.png)

*Start typing to filter all 15 items live. Use `↑`/`↓` to move, `⇧` `↑`/`↓` or `Pg↑`/`Pg↓` to jump 5 rows, `Home`/`End` for first or last when search is empty, `⏎` to run, and `⎋` to clear search or close.*

- **Terminal** items run in a floating Omarchy presentation terminal so you see full output and confirmation. Closing that terminal returns you to **Cheatsheet Configuration**.
- **Toggle** items update and save preferences immediately without leaving the menu.
- **Action** items run an immediate panel action without leaving the menu, such as moving the panel to the next monitor.
- **Manual** opens this manual in an Omarchy webapp window.

## 1. Install Default Hyprland Bindings

![Install Default Hyprland Bindings row in Cheatsheet Configuration](../../site/assets/cfg-01-bindings.png)

Writes all 22 `❖` `⌃` `⌥` cheat sheet hotkeys (including `❖` `⌃` `⌥` `⇧` `L` for next monitor) into `~/.config/hypr/cheatsheet-keyboard.lua`, adds a single managed `dofile(...)` loader line to `~/.config/hypr/bindings.lua`, and reloads Hyprland. Non-conflicting defaults already register in memory on Hyprland Lua sessions while the plugin is enabled; use this action when you want persistent dotfile bindings, a custom prefix, or migration of older unmanaged cheatsheet lines. It checks for hotkey collisions and adapts punctuation for ISO layouts.

```bash
python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py bindings --apply && hyprctl reload
```

## 2. Install Default + Dock Bindings

![Install Default + Dock Bindings row in Cheatsheet Configuration](../../site/assets/cfg-02-dock-bindings.png)

Installs everything from **Install Default Hyprland Bindings** plus two Omarchy Dock hotkeys (24 total). `❖` `⌃` `⌥` `V` toggles Omarchy Dock visibility, and `❖` `⌃` `⌥` `J` cycles the dock edge while skipping the edge holding `omarchy bar`. See [Dock & Notifications](use.md).

```bash
python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py bindings --include-dock --apply && hyprctl reload
```

## 3. Check Bindings & Run Doctor

![Check Bindings & Run Doctor row in Cheatsheet Configuration](../../site/assets/cfg-03-doctor.png)

Runs a read-only health check. It verifies plugin files, the installed directory, `shell.json` registration, `library/`, `omarchy-default-agent`, Hyprland bindings and conflict count, the Herdr binary, preferences JSON, config JSON, and personal overrides in `${XDG_DATA_HOME:-$HOME/.local/share}/omarchy-cheatsheet/shortcuts/`. It warns when a legacy `funcoder-app-shortcuts` override takes precedence over a bundled shortcut sheet.

```bash
python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py bindings --check ; python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py doctor
```

## 4 & 5. Apply Layered Chord Rebinds (Two Choices)

![Apply Layered Chord Rebinds + Take Over Super+K row in Cheatsheet Configuration](../../site/assets/cfg-04b-rebinds-super-k.png)

![Apply Layered Chord Rebinds (Don't Take Over Super+K) row in Cheatsheet Configuration](../../site/assets/cfg-04-rebinds.png)

> [!WARNING]
> **Warning: This changes some Omarchy defaults**
>
> Applying layered chord rebinds unbinds stock Hyprland `Alt+Tab`, `Alt+Shift+Tab`, `Ctrl+Alt+Tab`, `Ctrl+Alt+Shift+Tab`, and `Ctrl+Alt+Delete`. It remaps window cycling, workspace and monitor `PgUp`/`PgDn`, group reorder, and window resize onto `SUPER`. This profile is optional, so enable it only if you want the layered layout in [Even Better Omarchy Keyboard](keyboard.md).

Two options appear in Cheatsheet Configuration so you can choose whether to replace Omarchy's built-in `❖` `K` keybindings menu or keep it:

- **Apply Layered Chord Rebinds + Take Over Super+K** — applies the layered chord profile, binds `❖` `K` directly to Keyboard Cheatsheet, and moves Omarchy's built-in Keybindings menu to `❖` `⌃` `⌥` `K`.
- **Apply Layered Chord Rebinds (Don't Take Over Super+K)** — applies the layered chord profile while keeping stock `❖` `K` as Omarchy's Keybindings menu and keeping Keyboard Cheatsheet on `❖` `⌃` `⌥` `K`.

Both write into the managed rebinds section inside `~/.config/hypr/cheatsheet-keyboard.lua`, so switching between them is safe and reversible.

```bash
# Keep stock Super + K
python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py rebinds --apply && hyprctl reload

# Take over Super + K (moves stock Keybindings to Super + Ctrl + Alt + K)
python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py rebinds --take-over-super-k --apply && hyprctl reload
```

## 6. Enable Multi-Window Herdr Tracking

![Enable Multi-Window Herdr Tracking row in Cheatsheet Configuration](../../site/assets/cfg-05-herdr-apply.png)

Installs the bundled `cheatsheet-herdr` wrapper without touching `/usr/share/omarchy/` so two or more stock Herdr windows sharing one server still track the exact focused pane. Skip this if you run the [patched Herdr build](herdr.md) or only one Herdr window.

```bash
python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py herdr --apply && hyprctl reload
```

## 7. Restore Stock Omarchy Herdr

![Restore Stock Omarchy Herdr row in Cheatsheet Configuration](../../site/assets/cfg-06-herdr-restore.png)

Cleanly removes the managed `Herdr.desktop`, `cheatsheet-herdr-terminal`, and `cheatsheet-herdr` files along with the `ntw.cheatsheet.herdr` binding block from `~/.config/hypr/bindings.lua`, then reloads Hyprland to return Omarchy to its stock Herdr launcher.

```bash
python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py herdr --restore && hyprctl reload
```

## 8. Build & Install Patched Herdr (v0.9.5)

![Build and Install Patched Herdr (v0.9.5) row in Cheatsheet Configuration](../../site/assets/cfg-07-patched-herdr-build.png)

> [!CAUTION]
> **Do Not Report Patched-Build Issues Upstream**
>
> Always reproduce any issue on unpatched stock `/usr/bin/herdr` before contacting the Herdr developers. Report patched-build bugs on [ntwest/ntw-omarchy-herdr-patches](https://github.com/ntwest/ntw-omarchy-herdr-patches/issues).

Clones or updates `ntwest/ntw-omarchy-herdr-patches`, checks out upstream Herdr `v0.9.5`, applies the five patches, and builds `~/.local/bin/herdr` without root so `/usr/bin/herdr` stays untouched. It also installs the `herdr-last-tab` helper, merges the key profile non-destructively into `~/.config/herdr/config.toml`, and installs the personal `tui_herdr.json` cheat-sheet override. See [Custom Herdr & Patches](herdr.md) for full details.

```bash
python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py patched-herdr --install
```

## 9. Remove Patched Herdr & Config

![Remove Patched Herdr and Config row in Cheatsheet Configuration](../../site/assets/cfg-08-patched-herdr-remove.png)

Removes the patched `~/.local/bin/herdr` binary, the `herdr-last-tab` helper, the `tui_herdr.json` override, and the local build cache. It also strips the managed `# >>> ntw-omarchy-herdr-patches` blocks from `~/.config/herdr/config.toml`, restores shadowed keys, and returns immediately to stock `/usr/bin/herdr`.

```bash
python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py patched-herdr --remove
```

## 10. Keep Tab on Switch

![Keep Tab on Switch toggle row in Cheatsheet Configuration](../../site/assets/cfg-07-keep-tab.png)

**Default: On.** Keeps Desktop, Window, Apps, System, or a shared nested tab such as Herdr or tmux selected when you move between windows or panes. Switching between different main apps still follows focus automatically. Saved in `~/.local/state/omarchy/cheatsheet-prefs.json`.

```bash
omarchy-shell shell call ntw.cheatsheet toggleKeepTab '{}'
```

## 11. Hide XF86 Media Keys

![Hide XF86 Media Keys toggle row in Cheatsheet Configuration](../../site/assets/cfg-08-hide-xf86.png)

**Default: Off.** Hides dedicated hardware `XF86` volume, mute, brightness, and media rows on the Desktop and System tabs for cleaner lists on keyboards without dedicated media keys.

```bash
omarchy-shell shell call ntw.cheatsheet toggleHideXf86 '{}'
```

## 12. Key Symbol Hover Tooltips

![Key Symbol Hover Tooltips toggle row in Cheatsheet Configuration](../../site/assets/cfg-09-key-hover.png)

**Default: Off.** When turned **On**, hovering over any keycap symbol in the live cheat sheet panel shows a tooltip with the key's full name, such as `❖` → `Super`, `⌥` → `Alt`, or `⏎` → `Return / Enter`. See [Key Symbols](use.md).

```bash
omarchy-shell shell call ntw.cheatsheet toggleKeyHoverTooltips '{}'
```

## 13. Follow Focused Monitor

![Follow Focused Monitor toggle row in Cheatsheet Configuration](../../site/assets/cfg-13-follow-monitor.png)

**Default: Off.** When **Off**, the panel stays pinned to one monitor and you move it with `❖` `⌃` `⌥` `⇧` `L` (falling back to the focused monitor if the pinned display is unplugged). When turned **On**, the panel follows whichever monitor has focus and disables the Next Monitor hotkey.

```bash
omarchy-shell shell call ntw.cheatsheet toggleFollowFocusedMonitor '{}'
```

## 14. Display on All Monitors

![Display on All Monitors toggle row in Cheatsheet Configuration](../../site/assets/cfg-14-all-monitors.png)

**Default: Off.** When turned **On**, displays a docked cheat sheet panel on every connected monitor and disables the Next Monitor hotkey. Pressing `❖` `⌃` `⌥` `L` moves only the panel on the currently focused monitor, remembering each screen's edge independently.

```bash
omarchy-shell shell call ntw.cheatsheet toggleShowOnAllMonitors '{}'
```

## 15. Open Cheatsheet Manual

![Open Cheatsheet Manual row in Cheatsheet Configuration](../../site/assets/cfg-10-manual.png)

Closes the configuration menu and opens this companion manual in an Omarchy webapp window, reusing the existing manual window if it is already open.

```bash
omarchy-shell shell call ntw.cheatsheet openManual '{}'
```

> [!TIP]
> **Next: [Using the Panel →](use.md)**
>
> Explore live search, held-key highlighting, manual deep-links, and dock layout.
