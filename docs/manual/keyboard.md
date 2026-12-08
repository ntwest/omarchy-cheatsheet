---
kind: reference
status: active
last_verified: 2026-12-08
---

# Even Better Omarchy Keyboard

> Web version: [https://ntwest.github.io/omarchy-cheatsheet/keyboard.html](https://ntwest.github.io/omarchy-cheatsheet/keyboard.html)

The keyboard setup of Omarchy is already great. But I think it can be even better.

## Enabling Layered Rebinds

Layered rebinds are opt-in and replace four stock Omarchy defaults while leaving every other binding intact. All changes live in `~/.config/hypr/cheatsheet-keyboard.lua`, and you can remove them cleanly anytime.

> [!WARNING]
> **How to enable**
>
> Open [Cheatsheet Configuration](configure.md) with `❖` `Space` → **Cheatsheet Configuration** or `❖` `⌃` `⌥` `⇧` `K`, then choose either **Apply Layered Chord Rebinds (Keep Stock Super+K)** or **Apply Layered Chord Rebinds + Take Over Super+K**. Because Keyboard Cheatsheet reads live Hyprland bindings, the **Desktop** and **Window** tabs update automatically with zero manual JSON edits.

### Optional Super + K Takeover

**Apply Layered Chord Rebinds + Take Over Super+K** swaps the cheatsheet toggle onto `❖` `K` and moves Omarchy's built-in Keybindings menu to `❖` `⌃` `⌥` `K`. Choose **Apply Layered Chord Rebinds (Keep Stock Super+K)** instead if you want to leave stock `❖` `K` untouched and keep Keyboard Cheatsheet on `❖` `⌃` `⌥` `K`.

After enabling, run **Check Bindings & Run Doctor** inside [Cheatsheet Configuration](configure.md) to confirm zero hotkey conflicts and a clean 10-point health check.

## Why Rebind Stock Omarchy Hotkeys?

Most stock Omarchy desktop actions already live on `❖`, which makes the default setup clean out of the box. See the official [Omarchy Manual — Hotkeys](https://omarchy.org/manual/#hotkeys) for the full default list.

A few legacy shortcuts still sit on `⌥` and `⌃` `⌥`, including `⌥` `⇥` for cycling windows, `⌃` `⌥` `⇥`, and `⌃` `⌥` `Del`. They feel familiar from Windows or traditional Linux desktops, but they break the rule that `❖` owns the desktop. They also carve holes out of the `⌃` `⌥` layer that multiplexers like Herdr and the apps underneath can otherwise claim cleanly.

**We can fix everything.** Those old keys are legacy habits, and muscle memory adapts in a day or two. Moving the last few desktop holdouts onto `❖` gives every layer of your system a clean, predictable modifier rule that never fights another layer.

### Replaced Stock Bindings

Four stock Omarchy bindings move onto `❖` to free `⌥` and `⌃` `⌥` for Herdr, browsers, and terminal apps.

| Action | Stock Omarchy | New Binding | Why |
| --- | --- | --- | --- |
| Cycle windows in workspace | `⌥` `⇥` / `⌥` `⇧` `⇥` | `❖` `⇥` / `❖` `⇧` `⇥` | Retires legacy `Alt+Tab` so desktop window switching stays on `Super` and apps keep bare `Alt`. |
| Previous / next workspace | `❖` `⇥` / `❖` `⇧` `⇥` | `❖` `Pg↑` / `Pg↓` | Frees `❖` `⇥` for window cycling and gives workspaces a natural page-up/down flow. |
| Previous / next monitor | `⌃` `⌥` `⇥` / `⌃` `⌥` `⇧` `⇥` | `❖` `⌃` `Pg↑` / `Pg↓` | Frees `⌃` `⌥` `⇥` for Herdr and browser tab cycling, and extends the `❖` `Pg↑`/`Pg↓` pattern with `⌃` for monitors. |
| Close all windows | `⌃` `⌥` `Del` | `❖` `⌥` `Del` | Keeps destructive desktop actions on `❖` and frees `⌃` `⌥` `Del`. |

### New Additive Bindings

These new bindings leave every stock Omarchy default untouched. Stock `❖` `-` / `=` tap-step resizing keeps working as usual.

| Action | New Binding | Why |
| --- | --- | --- |
| Move window within group | `❖` `[` / `]` | Reorders grouped windows cleanly. On ISO layouts, it uses the two physical keys to the right of `P` so you never need AltGr. |
| Direct 20 px window resize | `❖` `⌃` `⇧` `←` `→` `↑` `↓` | Adds hold-to-repeat arrow resizing on `❖` alongside stock `❖` `-`/`=`, while pane resizing stays inside Herdr. |

## Suggested Layering: Tying Omarchy's Layers to Custom Herdr

Omarchy already separates your keyboard into clean natural layers: Hyprland owns `❖` for desktop and window management, while your shell, editors, and coding agents own `⌃`, `⌥`, and bare keys. The four rebinds above finish that separation by moving the last `⌥` and `⌃` `⌥` holdouts onto `❖`.

Those four rebinds free the entire `⌃` `⌥` middle layer for a terminal multiplexer or container app. [Custom Herdr](herdr.md) builds directly on this layout: Herdr claims `⌃` `⌥` and a tmux-style `⌃` `Space` prefix for workspaces, tabs, and panes. Hyprland stays on `❖`, the cheat sheet stays on `❖` `⌃` `⌥`, and everything inside your terminal stays unblocked.

| Layer | Modifier Namespace | Responsibilities |
| --- | --- | --- |
| **Desktop (Omarchy / Hyprland)** | `❖` (+ `⇧` / `⌃` / `⌥`) | Window cycling, workspace & monitor switching, group ordering, tiling layout, window resize, close all |
| **Keyboard Cheatsheet** | `❖` `⌃` `⌥` | Toggle, search, tabs, paging, edge cycling, next monitor, resize, transparency, guide toggles, configure, manual |
| **Multiplexer / Container ([Custom Herdr](herdr.md))** | `⌃` `⌥` (direct) & `⌃` `Space` (prefix) | Herdr workspaces, tabs, pane focus/swap/split/zoom/close, browser container tabs |
| **Terminal, editor & agent** | `⌃`, `⌥`, bare keys | Shell readline, Neovim, and Codex/Claude/Grok/Pi, unblocked by Hyprland or Herdr |

> [!NOTE]
> **Continue to Custom Herdr**
>
> With `⌃` `⌥` freed from Hyprland, head to [Custom Herdr & Patches](herdr.md) to set up Herdr's keyboard-first `config.toml` and optional patches.
