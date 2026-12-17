---
kind: reference
status: active
last_verified: 2026-12-08
---

# Getting Started

> Web version: [https://ntwest.github.io/omarchy-cheatsheet/](https://ntwest.github.io/omarchy-cheatsheet/)

This docked shortcut panel tracks your focused window, nested terminal programs, web apps, and Herdr panes. Manage every option through the built-in Omarchy configuration app.

![Close-up of the docked Omarchy Cheatsheet panel showing Omawrite tabs, Key Reference legend, and four grouped shortcut columns](../../site/assets/panel-closeup.png)

*The docked panel shows the active app tab, the Key Reference legend, and compact grouped shortcut columns.*

## What the Panel Includes

- **Live Desktop Bindings:** Reads your live Hyprland config across [Desktop, Window, Apps & System tabs](tabs.md).
- **85 Bundled Apps & Layers:** Covers GUI apps, TUIs, web apps, and nested terminal, tmux, and Herdr panes.
- **Keypress Highlighting:** Lights up held keys and ready chords in real time.
- **Instant Shortcut Search:** Filters by action, keycap, or alias across every visible tab.
- **Agent-Powered Customization:** Refreshes app keys or customizes overrides with your AI agent.
- **Optional Layered Keybinds:** Adds collision-free [desktop](keyboard.md) and [Herdr](herdr.md) rebinds when you opt in.

## Keypress Highlighting

The panel highlights matching keycaps live as you press keys, and **this manual page works the same way**. Hold `⌥`, `⌃`, or `⌃`+`⇧` now to watch the chords below and the Key Reference under the left menu respond:

> [!TIP]
> **Try it live right here**
>
> Hold `⌃` alone for a white partial match. Then add `⇧` or `⌥` to highlight the matching chord in the accent color once every required modifier is down:
>
> `⌥` `⇥` `⌃` `⇧` `C` `⌃` `⌥` `Del` `❖` `⌃` `⌥` `K`

In the real panel, Hyprland Lua highlights held modifiers system-wide, including `❖` Super combos that browsers cannot capture. Partial modifier holds light up in foreground white. Once **every modifier for a chord is held**, those keycaps switch to the active theme accent color (green in the Solitude screenshot below) so ready shortcuts stand out before you tap the final key.

![Close-up comparing four held-key states: key not down, partial modifiers held, all chord modifiers held ready for the final key, and full chord pressed](../../site/assets/held-key-states.png)

***Four panel states:** resting key, white highlight for partial modifiers, active theme accent color (green in Solitude) when all chord modifiers are held ready for the final key, and full chord pressed.*

> [!NOTE]
> **Modifier-only highlighting on current Hyprland:** On Hyprland versions without a synchronous Lua lock-state check (including v0.57.2), the panel never attaches a global key listener. It polls only `❖` Super, `⌃` Ctrl, and `⌥` Alt, plus `⇧` Shift while one of those is held, so the final key in a chord will not light up. Full-key highlighting (state 4 above) turns on automatically if and when Hyprland exposes `hl.is_locked()` or `hl.is_session_locked()`.

## Instant Shortcut Search

Press `❖` `⌃` `⌥` `/` anytime to search the active app, all four global tabs, and the Cheatsheet Guide at once without leaving your workflow. The four global tabs are [Desktop, Window, Apps, and System](tabs.md). Search matches action names, keycaps, and common synonyms, and returns focus as soon as you press `⎋`:

![Omarchy Cheatsheet live search filtered to fullscreen, showing both Omawrite and Related Window matches](../../site/assets/panel-search.png)

***Live cross-tab search:** typing `fullscreen` finds Omawrite's `F11` beside the related Hyprland window bindings `❖` `F` and `❖` `⌃` `F`.*

## Live Focus Switching & Bundled Apps

The plugin ships **85 bundled app libraries** covering Omarchy GUI apps, terminal TUIs, and web apps with verified upstream docs links. It sees through terminals, tmux, and Herdr panes to show tabs for both the multiplexer and the foreground program or coding agent. The panel updates automatically as you move focus and never steals it:

![Omarchy Manual focused on the left next to Omawrite, with the docked bottom cheat sheet showing Omarchy Manual web app shortcuts](../../site/assets/panel-bottom.png)

***1. Omarchy Manual focused on the left:** the bottom panel detects `omarchy.org` as a web app and shows its Search Palette, Theme Picker, and Page & Webview shortcuts.*

![Omawrite focused on the right next to Omarchy Manual, with the docked bottom cheat sheet switched automatically to Omawrite shortcuts](../../site/assets/panel-bottom-switch.png)

***2. Switch focus to Omawrite on the right:** the active window border moves right, and the cheat sheet immediately switches to Omawrite's File, Edit & Format, Find & Replace, and View & Help shortcuts.*

### Nested Pass-Through Inside Herdr

Focus switching does not stop at the window boundary. Inside a terminal multiplexer like [Herdr](herdr.md) or tmux, the cheat sheet reads the active pane directly. It shows tabs for **both** the foreground program and Herdr itself, and switches automatically as you move between panes in the same window:

![Herdr terminal workspace manager with Neovim focused in the left pane and Lazygit in the right pane, while the docked bottom cheat sheet shows Neovim and Herdr tabs](../../site/assets/panel-herdr-nvim.png)

***3. Neovim focused in the left Herdr pane:** the panel detects the foreground TUI through Herdr and opens **Neovim** beside the **Herdr** multiplexer tab.*

![Same Herdr window with focus moved to the Lazygit pane on the right, while the docked bottom cheat sheet automatically switches from Neovim to Lazygit alongside the Herdr tab](../../site/assets/panel-herdr-lazygit.png)

***4. Focus moved to Lazygit in the right pane of the same window:** the active pane border shifts right, and the cheat sheet switches from **Neovim** to **Lazygit** while keeping the **Herdr** tab one chord away.*

## Cheatsheet Guide

You can trigger every cheat sheet control from the keyboard or with a click. The panel starts compact with the guide hidden. Press `❖` `⌃` `⌥` `I` or click **Show Cheatsheet Guide** anytime to reveal every control across the top:

![Omarchy Cheatsheet panel with the full Cheatsheet Guide expanded above Omawrite shortcuts](../../site/assets/panel-guide-open.png)

***Cheatsheet Guide open:** every panel command, toggle, manual link, and Configure Cheatsheet action has a hotkey and responds to clicks.*
