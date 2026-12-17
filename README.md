<!-- markdownlint-disable MD033 MD041 -->
<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="site/assets/logo-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="site/assets/logo-light.svg">
  <img alt="Super K — Keyboard Cheatsheet" src="site/assets/logo-dark.svg" width="189" height="189">
</picture>

# Keyboard Cheatsheet

**Every shortcut, always in sight.**

<p>
  <a href="https://omarchy.org/manual/"><img src="https://img.shields.io/badge/Omarchy-Plugin-7aa2f7?style=flat-square&labelColor=1f2328" alt="Omarchy Plugin"></a>
  <a href="https://github.com/ntwest/omarchy-cheatsheet"><img src="https://img.shields.io/badge/Version-1.2.0-7aa2f7?style=flat-square&labelColor=1f2328" alt="Version 1.2.0"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-7aa2f7?style=flat-square&labelColor=1f2328" alt="License MIT"></a>
  <a href="https://github.com/ntwest/omarchy-cheatsheet/stargazers"><img src="https://img.shields.io/github/stars/ntwest/omarchy-cheatsheet?style=flat-square&color=7aa2f7&labelColor=1f2328" alt="GitHub stars"></a>
  <a href="https://ntwest.github.io/omarchy-cheatsheet/"><img src="https://img.shields.io/badge/Manual-Live-7aa2f7?style=flat-square&labelColor=1f2328" alt="Live Manual"></a>
</p>

</div>
<!-- markdownlint-enable MD033 MD041 -->

Getting back to the keyboard after leaving Windows or Mac can be tough. **Keyboard Cheatsheet** for Omarchy makes it easy and fun — it docks cleanly along any screen edge, follows whatever app, browser web app, or terminal tool you are using, and shows the exact keys right beside your work while you build muscle memory.

<!-- markdownlint-disable-next-line MD034 -->
https://github.com/user-attachments/assets/1e777799-dae5-48ee-86be-e76b44cd243c

Read the **[Omarchy Cheatsheet Manual](https://ntwest.github.io/omarchy-cheatsheet/)** [\[md\]](docs/manual/index.md)

## Why you will love it

- **Follows what you are actually doing:** Detects desktop apps, Chrome/Chromium web apps by domain, and TUI tools running inside terminals, `tmux`, or `Herdr` (including nested panes like Neovim or Lazygit).
- **Live key highlights as you hold modifiers:** Hold `Super`, `Ctrl`, or `Alt`, plus `Shift` in chords, and watch matching shortcuts light up in real time — no more guessing what a chord does.
- **Instant search without leaving your workflow:** Press `Super + Ctrl + Alt + /` to search across every app and desktop shortcut by action name, key, or plain-English alias.
- **Stays out of your way:** Docks on any edge (`right`, `top`, `left`, `bottom`), retiles windows cleanly around it, stays pinned to one monitor by default (`Super + Ctrl + Alt + Shift + L` moves it to the next display, or toggle **Follow Focused Monitor**), and matches your live Omarchy theme, gaps, and border.
- **Built-in agent lookup & customization:** Missing an app? Press one key to let Omarchy's default agent extract shortcuts from your real configs or interactively customize any sheet.
- **One-click Configuration Menu:** Press `Super + Ctrl + Alt + Shift + K` to install bindings, optionally take over `Super + K`, enable layered chord rebinds, set up patched Herdr, toggle preferences, or run diagnostics — no terminal gymnastics required.

## Quick start

```bash
omarchy plugin add https://github.com/ntwest/omarchy-cheatsheet.git --enable
~/.config/omarchy/plugins/ntw.cheatsheet/setup
```

On Hyprland Lua sessions, non-conflicting `Super + Ctrl + Alt` defaults register automatically in memory while enabled (so `Super + Ctrl + Alt + K` works immediately with zero `~/.config/hypr/` edits). Press `Super + Space`, type **Cheatsheet**, and open **Cheatsheet Configuration** to persist bindings to `~/.config/hypr/`, add dock hotkeys, or optionally take over `Super + K`. See [Install & Setup](https://ntwest.github.io/omarchy-cheatsheet/install.html) [\[md\]](docs/manual/install.md) for full instructions.

## Full manual & guides

Everything else lives in the **[Omarchy Cheatsheet Manual](https://ntwest.github.io/omarchy-cheatsheet/)** [\[md\]](docs/manual/index.md):

- [Install & Setup](https://ntwest.github.io/omarchy-cheatsheet/install.html) [\[md\]](docs/manual/install.md) — plugin install, hotkeys, and ISO/ANSI layouts
- [Configure Menu](https://ntwest.github.io/omarchy-cheatsheet/configure.html) [\[md\]](docs/manual/configure.md) — all 15 menu actions, toggles, and multi-monitor options
- [Using the Panel](https://ntwest.github.io/omarchy-cheatsheet/use.html) [\[md\]](docs/manual/use.md) — every hotkey, search, resizing, and key symbols
- [Tabs & Layout](https://ntwest.github.io/omarchy-cheatsheet/tabs.html) [\[md\]](docs/manual/tabs.md) — nested app tabs, sticky tabs, and desktop/system tabs
- [Customizing Apps](https://ntwest.github.io/omarchy-cheatsheet/apps.html) [\[md\]](docs/manual/apps.md) — built-in library, user overrides, and agent lookup
- [Even Better Omarchy Keyboard](https://ntwest.github.io/omarchy-cheatsheet/keyboard.html) [\[md\]](docs/manual/keyboard.md) — optional layered modifier profile and `Super + K` takeover
- [Patched Herdr (v0.9.5)](https://ntwest.github.io/omarchy-cheatsheet/herdr.html) [\[md\]](docs/manual/herdr.md) — optional terminal multiplexer keyboard patches

## Requirements, Update & Removal

- **Requirements:** `omarchy-shell` / Quickshell, `python3`, and Hyprland (`hyprctl`, 0.56+ for live held-key highlights); `herdr` and `omarchy-default-agent` are optional.
- **Update:** `omarchy plugin update`
- **Uninstall:** Remove any managed bindings/launcher entry first so Hyprland reloads cleanly, then remove the plugin:

```bash
S=~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py
python3 "$S" bindings --remove
python3 "$S" rebinds --remove
python3 "$S" herdr --restore
python3 "$S" desktop-app --remove
hyprctl reload
omarchy plugin remove ntw.cheatsheet
```

Optionally remove saved preferences and custom/cached shortcuts:

```bash
rm -f ~/.local/state/omarchy/cheatsheet-prefs.json
rm -rf ~/.local/share/omarchy-cheatsheet
```

## License & credits

MIT License. Built for [Omarchy](https://omarchy.org/manual/) with inspiration from [funcoder/omarchy-app-shortcuts](https://github.com/funcoder/omarchy-app-shortcuts). See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
