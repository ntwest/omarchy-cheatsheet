---
kind: reference
status: active
last_verified: 2026-12-16
---

# Install Omarchy Cheatsheet

> Web version: [https://ntwest.github.io/omarchy-cheatsheet/install.html](https://ntwest.github.io/omarchy-cheatsheet/install.html)

Two commands install the plugin and add **Cheatsheet Configuration** to your `❖` `Space` app launcher. From there, everything runs inside the configuration app.

## 1. Install the Plugin

Add and enable the plugin through Omarchy's plugin manager:

```bash
omarchy plugin add https://github.com/ntwest/omarchy-cheatsheet.git --enable
```

This command installs the panel into `~/.config/omarchy/plugins/ntw.cheatsheet` and registers it in `~/.config/omarchy/shell.json`. The plugin never edits `~/.config/hypr/` files automatically; instead, on Hyprland Lua sessions it registers non-conflicting default `❖` `⌃` `⌥` hotkeys in memory while enabled (and removes them on unload) so `❖` `⌃` `⌥` `K` works immediately. The next step adds the built-in configuration menu for persistent dotfile bindings, dock hotkeys, layered rebinds, Herdr setup, and panel toggles.

## 2. Add Cheatsheet Configuration to Super+Space

Run the bundled setup helper once to add **Cheatsheet Configuration** to your app launcher:

```bash
~/.config/omarchy/plugins/ntw.cheatsheet/setup
```

Now press `❖` `Space`, start typing `Cheatsheet`, and press `⏎` to open **Cheatsheet Configuration**.

![Centered Cheatsheet Configuration menu in the Solitude theme](../../site/assets/configure-menu.png)

*Cheatsheet Configuration opens centered on screen. Every setup action runs in a floating terminal and returns here when closed.*

## 3. First-Run Checklist

Inside **Cheatsheet Configuration**:

1. Select **Install Default Hyprland Bindings** and press `⏎`. Choose **Install Default + Dock Bindings** instead if you also want Omarchy Dock hotkeys.
2. When the floating terminal finishes, press any key to close it and return automatically to **Cheatsheet Configuration**.
3. Run **Check Bindings & Run Doctor** to confirm all 10 health checks report `[OK]`.
4. Press `⎋` to close the menu, then press `❖` `⌃` `⌥` `K` to show the cheat sheet.

> [!TIP]
> **Next: [Configure →](configure.md)**
>
> Walk through all 15 items in **Cheatsheet Configuration**, covering bindings, doctor diagnostics, layered chord rebinds, multi-window Herdr tracking, and panel toggles.

## 4. Update & Uninstall

Update anytime with `omarchy plugin update`. To uninstall cleanly, remove the managed Hyprland bindings and launcher entry before removing the plugin so Hyprland reloads without a missing `dofile` target:

```bash
S=~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py
python3 "$S" bindings --remove
python3 "$S" rebinds --remove
python3 "$S" desktop-app --remove
# Optional: if you enabled Herdr tracking or patched Herdr:
# python3 "$S" herdr --restore
# python3 "$S" patched-herdr --remove
hyprctl reload
omarchy plugin remove ntw.cheatsheet
```

Optionally remove saved preferences and cached or personal app shortcut overrides:

```bash
rm -f ~/.local/state/omarchy/cheatsheet-prefs.json
rm -rf ~/.local/share/omarchy-cheatsheet
```
