---
kind: process
status: active
last_verified: 2026-12-08
---

# Keyboard Cheatsheet

![Super K — Keyboard Cheatsheet](site/assets/logo-dark.svg)

Getting back to the keyboard after leaving Windows or Mac can be tough. **Keyboard Cheatsheet** for Omarchy makes it easy and fun — it docks cleanly along any screen edge, follows whatever app, browser web app, or terminal tool you are using, and shows the exact keys right beside your work while you build muscle memory.

**[Read the Full Manual →](https://ntwest.github.io/omarchy-cheatsheet/)**

![Omarchy Manual open above the docked bottom Keyboard Cheatsheet panel showing web app shortcuts and Key Reference](preview.png)

## Why you will love it

- **Follows what you are actually doing:** Detects desktop apps, Chrome/Chromium web apps by domain, and TUI tools running inside terminals, `tmux`, or `Herdr` (including nested panes like Neovim or Lazygit).
- **Live key highlights as you hold modifiers:** Hold `Super`, `Ctrl`, `Alt`, or `Shift` and watch matching shortcuts light up in real time — no more guessing what a chord does.
- **Instant search without leaving your workflow:** Press `Super + Ctrl + Alt + /` to search across every app and desktop shortcut by action name, key, or plain-English alias.
- **Stays out of your way:** Docks on any edge (`right`, `top`, `left`, `bottom`), retiles windows cleanly around it, stays pinned to one monitor by default (`Shift + L` moves it to the next display, or toggle **Follow Focused Monitor**), and matches your live Omarchy theme, gaps, and border.
- **Built-in agent lookup & customization:** Missing an app? Press one key to let Omarchy's default agent extract shortcuts from your real configs or interactively customize any sheet.
- **One-click Configuration Menu:** Press `Super + Ctrl + Alt + Shift + K` to install bindings, optionally take over `Super + K`, enable layered chord rebinds, set up patched Herdr, toggle preferences, or run diagnostics — no terminal gymnastics required.

## Quick start

```bash
git clone https://github.com/ntwest/omarchy-cheatsheet.git
cd omarchy-cheatsheet
./install.sh
```

Then open **Cheatsheet Configuration** to install the default Hyprland bindings and reload:

```bash
omarchy-shell shell call ntw.cheatsheet configure '{}'
```

## Full manual & guides

Everything else lives in the **[Omarchy Cheatsheet Manual](https://ntwest.github.io/omarchy-cheatsheet/)**:

- [Install & Setup](https://ntwest.github.io/omarchy-cheatsheet/install.html) — plugin install, hotkeys, and ISO/ANSI layouts
- [Configure Menu](https://ntwest.github.io/omarchy-cheatsheet/configure.html) — all 15 menu actions, toggles, and multi-monitor options
- [Using the Panel](https://ntwest.github.io/omarchy-cheatsheet/use.html) — every hotkey, search, resizing, and key symbols
- [Tabs & Layout](https://ntwest.github.io/omarchy-cheatsheet/tabs.html) — nested app tabs, sticky tabs, and desktop/system tabs
- [Customizing Apps](https://ntwest.github.io/omarchy-cheatsheet/apps.html) — built-in library, user overrides, and agent lookup
- [Even Better Omarchy Keyboard](https://ntwest.github.io/omarchy-cheatsheet/keyboard.html) — optional layered modifier profile and `Super + K` takeover
- [Patched Herdr (v0.9.5)](https://ntwest.github.io/omarchy-cheatsheet/herdr.html) — optional terminal multiplexer keyboard patches

## License & credits

MIT License. Built for [Omarchy](https://omarchy.org/manual/) with inspiration from [funcoder/omarchy-app-shortcuts](https://github.com/funcoder/omarchy-app-shortcuts). See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
