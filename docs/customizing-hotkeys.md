---
kind: guide
status: active
last_verified: 2026-12-05
---

# Customizing hotkeys for an Omarchy, Herdr, and agent workflow

## Defaults first

Out of the box, `ntw.cheatsheet` shows **your system's own defaults** and ships zero personal keybinding overrides:

- **Desktop, Window, Apps, and System tabs** are read live from `omarchy menu keybindings --print`. On a fresh Omarchy install you see stock Omarchy bindings; if you rebind keys in `~/.config/hypr/bindings.lua`, the cheat sheet reflects your live bindings automatically.
- **Bundled app tabs (`library/`)** ship stock upstream defaults for Omarchy 4.6 / RC GUI, TUI, and web apps (including stock `herdr`, `foot`, `tmux`, `lazygit`, `btop`, `pi`, and `vi`).
- **Your personal app overrides** live outside the plugin in `~/.local/share/omarchy-cheatsheet/shortcuts/<key>.json` with `"source": "user"` and `"checked": "<date>"`, so plugin updates never overwrite your customizations.

## Tooling for customizing your setup

Use [scripts/cheatsheet-setup.py](../scripts/cheatsheet-setup.py) to customize bindings, app overrides, and panel preferences safely:

```bash
# Preview and apply cheatsheet bindings with your chosen modifier prefix
python3 scripts/cheatsheet-setup.py bindings --prefix "SUPER + CTRL + ALT" --dry-run
python3 scripts/cheatsheet-setup.py bindings --prefix "SUPER + CTRL + ALT" --apply

# Scaffold a personal override for an app whose keys you customized
python3 scripts/cheatsheet-setup.py override tui:herdr
# After editing ~/.local/share/omarchy-cheatsheet/shortcuts/tui_herdr.json:
python3 scripts/cheatsheet-setup.py override tui:herdr --mark-checked

# Customize panel preferences (sizes, sticky tabs, XF86 visibility, lookup agent)
python3 scripts/cheatsheet-setup.py prefs --keep-tab true --hide-xf86 false --agent auto

# Run a full health check
python3 scripts/cheatsheet-setup.py doctor
```

## Layered modifier pattern (Omarchy + Herdr + coding agents)

When running terminal coding agents inside a multiplexer (such as Herdr or tmux) on Hyprland, key collisions happen when multiple layers claim `Alt + Tab`, `Ctrl + Alt + ...`, or `Ctrl + B`. A clean way to eliminate collisions is to assign each layer its own modifier namespace:

| Layer | Modifier namespace | Responsibilities |
| --- | --- | --- |
| **Desktop (Hyprland)** | `SUPER` (+ `SHIFT` / `CTRL` / `ALT`) | Window cycling, workspace & monitor switching, tiling layout, window resizing, close all |
| **Cheat sheet** | `SUPER + CTRL + ALT` | Toggle, search, tab switching, paging, edge cycling, resize, guide toggles |
| **Multiplexer (Herdr)** | `Ctrl + Alt` (direct) + `Ctrl + Space` (prefix) | Workspaces, tabs, pane splits, zoom, close, pane resize |
| **Terminal, editor & agent** | `Ctrl`, `Alt`, bare keys | Normal shell, Neovim, and coding-agent shortcuts (unblocked by Hyprland or Herdr) |

### Step 1: Move conflicting desktop chords onto `SUPER`

You can apply the recommended overlay automatically with `scripts/cheatsheet-setup.py`:

```bash
python3 scripts/cheatsheet-setup.py rebinds --dry-run
python3 scripts/cheatsheet-setup.py rebinds --apply
```

Or create `~/.config/hypr/shared-keyboard.lua` manually and load it at the end of `~/.config/hypr/bindings.lua` with `dofile(os.getenv("HOME") .. "/.config/hypr/shared-keyboard.lua")`:

```lua
local function bind(keys, description, action, options)
  hl.unbind(keys)
  o.bind(keys, description, action, options)
end

-- Release chords owned by apps and multiplexers.
for _, keys in ipairs({
  "ALT + TAB", "ALT + SHIFT + TAB",
  "CTRL + ALT + TAB", "CTRL + ALT + SHIFT + TAB",
  "CTRL + ALT + DELETE",
}) do
  hl.unbind(keys)
end

-- Move window, workspace, monitor, group, and resize controls onto SUPER.
local function cycle(next_window)
  return function()
    hl.dispatch(hl.dsp.window.cycle_next({ next = next_window }))
    hl.dispatch(hl.dsp.window.bring_to_top())
  end
end

bind("SUPER + TAB", "Next window in current workspace", cycle(true))
bind("SUPER + SHIFT + TAB", "Previous window in current workspace", cycle(false))
bind("SUPER + Page_Up", "Previous workspace", hl.dsp.focus({ workspace = "e-1" }))
bind("SUPER + Page_Down", "Next workspace", hl.dsp.focus({ workspace = "e+1" }))
bind("SUPER + CTRL + Page_Up", "Previous monitor", hl.dsp.focus({ monitor = "-1" }))
bind("SUPER + CTRL + Page_Down", "Next monitor", hl.dsp.focus({ monitor = "+1" }))
bind("SUPER + ALT + DELETE", "Close all windows", "omarchy-hyprland-window-close-all")

bind("SUPER + bracketleft", "Move window earlier within group",
  hl.dsp.group.move_window({ forward = false }))
bind("SUPER + bracketright", "Move window later within group",
  hl.dsp.group.move_window({ forward = true }))

bind("SUPER + CTRL + SHIFT + LEFT", "Resize window left by 20 pixels",
  hl.dsp.window.resize({ x = -20, y = 0, relative = true }), { repeating = true })
bind("SUPER + CTRL + SHIFT + RIGHT", "Resize window right by 20 pixels",
  hl.dsp.window.resize({ x = 20, y = 0, relative = true }), { repeating = true })
bind("SUPER + CTRL + SHIFT + UP", "Resize window up by 20 pixels",
  hl.dsp.window.resize({ x = 0, y = -20, relative = true }), { repeating = true })
bind("SUPER + CTRL + SHIFT + DOWN", "Resize window down by 20 pixels",
  hl.dsp.window.resize({ x = 0, y = 20, relative = true }), { repeating = true })
```

Because `ntw.cheatsheet` reads live Hyprland bindings and matches actions by description, your remapped `SUPER` bindings automatically replace the stock chords on the **Desktop** and **Window** tabs.

### Step 2: Give Herdr `Ctrl + Alt` and `Ctrl + Space`

With `Ctrl + Alt + Tab` and `Ctrl + Alt + ...` freed from Hyprland, configure `~/.config/herdr/config.toml` so Herdr never steals `Ctrl + B` or bare `Ctrl` chords from your editor or coding agent:

```toml
[keys]
prefix = "ctrl+space"
split_horizontal = ["prefix+h", "ctrl+alt+shift+enter"]
split_vertical = ["prefix+v", "ctrl+alt+enter"]
close_pane = ["prefix+x", "ctrl+alt+x"]
zoom = ["prefix+z", "ctrl+alt+z"]
last_pane = ["prefix+;", "ctrl+alt+;"]
resize_mode = ["prefix+ctrl+left", "prefix+ctrl+down", "prefix+ctrl+up", "prefix+ctrl+right"]
new_tab = ["prefix+c", "ctrl+alt+t"]
rename_tab = ["prefix+r", "ctrl+alt+r"]
close_tab = ["prefix+k", "ctrl+alt+w"]
switch_tab = ["prefix+1..9", "ctrl+alt+1..9"]
previous_tab = ["prefix+p", "ctrl+alt+shift+tab"]
next_tab = ["prefix+n", "ctrl+alt+tab"]
new_workspace = ["prefix+shift+c", "ctrl+alt+shift+t"]
rename_workspace = ["prefix+shift+r", "ctrl+alt+shift+r"]
close_workspace = ["prefix+shift+k", "ctrl+alt+shift+w"]
previous_workspace = ["prefix+shift+p", "ctrl+alt+pageup"]
next_workspace = ["prefix+shift+n", "ctrl+alt+pagedown"]
```

### Step 3: Mirror your custom Herdr bindings in the cheat sheet

Scaffold a personal Herdr override and mark it checked so `library/tui_herdr.json` stays stock for everyone else while your machine shows your exact `Ctrl + Alt` / `Ctrl + Space` keys:

```bash
python3 scripts/cheatsheet-setup.py override tui:herdr
$EDITOR ~/.local/share/omarchy-cheatsheet/shortcuts/tui_herdr.json
python3 scripts/cheatsheet-setup.py override tui:herdr --mark-checked
```

### Step 4: Verify no conflicts

```bash
python3 scripts/cheatsheet-setup.py bindings --check
python3 scripts/cheatsheet-setup.py doctor
```
