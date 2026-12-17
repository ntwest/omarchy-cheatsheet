---
kind: guide
status: active
last_verified: 2026-12-07
---

# Seeing the wrong app from herdr?

The sheet can show another pane's shortcuts when two or more terminal windows share a Herdr server. When that happens and a Herdr tab (or an app running inside Herdr) is selected, the sheet shows **Seeing the wrong app from herdr?**.

Collie uses the API socket, so its connection does not count toward this message.

## How Omarchy configures Herdr

Stock Omarchy wires Herdr in three places under `/usr/share/omarchy/`:

1. **Keybinding** (`/usr/share/omarchy/default/hypr/bindings/applications.lua`): `SUPER + CTRL + RETURN` calls `{ omarchy = "terminal-herdr" }`.
2. **App launcher / dock entry** (`/usr/share/omarchy/applications/Herdr.desktop`): runs `omarchy-launch-terminal-herdr` with `StartupWMClass=org.omarchy.herdr`.
3. **Launcher script** (`/usr/share/omarchy/bin/omarchy-launch-terminal-herdr`): runs `omarchy-launch-or-focus org.omarchy.herdr "omarchy-launch-terminal --app-id=org.omarchy.herdr herdr"`.

`ntw.cheatsheet` bundles `helper/shortcuts.py` with stock Herdr support built in. For a single Herdr window, nothing extra is needed. If you keep multiple Herdr terminal windows open at the same time, switch Omarchy's Herdr launcher to the bundled per-window tracker (`cheatsheet-herdr`).

## Switch Omarchy to the cheatsheet Herdr launcher

Run the setup script from a terminal to preview (`--dry-run`) or apply (`--apply`) user-level overrides without touching `/usr/share/omarchy/`:

```bash
plugin="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/plugins/ntw.cheatsheet"
python3 "$plugin/scripts/cheatsheet-setup.py" herdr --dry-run
python3 "$plugin/scripts/cheatsheet-setup.py" herdr --apply
hyprctl reload
```

This creates four managed user-level items:

- `~/.local/bin/cheatsheet-herdr` (executable copy of the bundled client-socket observer)
- `~/.local/bin/cheatsheet-herdr-terminal` (wrapper matching stock `omarchy-launch-terminal-herdr`, launching `cheatsheet-herdr` inside `omarchy-launch-terminal --app-id=org.omarchy.herdr`)
- `~/.local/share/applications/Herdr.desktop` (overrides `/usr/share/omarchy/applications/Herdr.desktop` for the app menu and dock)
- A managed `-- >>> ntw.cheatsheet.herdr` block in `~/.config/hypr/bindings.lua` rebinding `SUPER + CTRL + RETURN` to `~/.local/bin/cheatsheet-herdr-terminal`

Verify at any time with:

```bash
python3 "$plugin/scripts/cheatsheet-setup.py" herdr --check
```

Open a **new Herdr window** after reloading Hyprland. To open an extra Herdr window with per-window tracking from any terminal, run:

```bash
omarchy-launch-terminal "$HOME/.local/bin/cheatsheet-herdr"
```

If you keep multiple Herdr builds, set `CHEATSHEET_HERDR_BIN=/usr/bin/herdr` to select a specific binary.

## Restore stock Omarchy Herdr

To undo every change and return to stock Omarchy's `omarchy-launch-terminal-herdr` and `SUPER + CTRL + RETURN` binding:

```bash
plugin="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/plugins/ntw.cheatsheet"
python3 "$plugin/scripts/cheatsheet-setup.py" herdr --restore
hyprctl reload
```

`--restore` removes only the files and `bindings.lua` block written by `herdr --apply` and preserves any hand-written `Herdr.desktop` or launcher script.
