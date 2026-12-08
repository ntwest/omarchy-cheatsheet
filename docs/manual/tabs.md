---
kind: reference
status: active
last_verified: 2026-12-08
---

# Desktop, Window, Apps & System Tabs

> Web version: [https://ntwest.github.io/omarchy-cheatsheet/tabs.html](https://ntwest.github.io/omarchy-cheatsheet/tabs.html)

The four global tabs read live bindings from `omarchy menu keybindings --print` with zero hardcoded overrides. Every change you make in `bindings.lua` appears automatically.

## Desktop Tab: Stock vs. Layered Rebinds

The Desktop tab lists workspace switching, scratchpads, menus, theme and background toggles, and notifications. When you enable the [layered rebinds](keyboard.md), workspace switching moves automatically from `❖` `⇥` to `❖` `Pg↑` / `Pg↓`.

![Desktop tab showing stock Omarchy bindings including Super+Tab for workspaces](../../site/assets/tab-stock-desktop.png)

***Stock Omarchy Desktop tab:** workspaces use `❖` `⇧` `⇥` / `⇥`.*

![Desktop tab showing layered rebinds with Super+PgUp and Super+PgDn for workspaces](../../site/assets/tab-custom-desktop.png)

***With layered rebinds enabled:** workspaces update automatically to `❖` `Pg↑` / `Pg↓`.*

## Window Tab: Stock vs. Layered Rebinds

The Window tab covers window focus, movement, resizing, floating, fullscreen, and tab groups. Compare the stock Omarchy defaults with the optional layered rebinds below.

![Window tab showing stock Omarchy bindings including Alt+Tab window focus and Ctrl+Alt+Del close all](../../site/assets/tab-stock-window.png)

***Stock Omarchy Window tab:** window cycling uses `⌥` `⇥` and close-all uses `⌃` `⌥` `Del`.*

![Window tab page 1 showing layered rebinds with Super+Tab window focus and Super+Alt+Del close all, with more below for Window Size and Groups on page 2](../../site/assets/tab-custom-window.png)

***Layered rebinds, page 1:** window cycling moves to `❖` `⇥` and close-all moves to `❖` `⌥` `Del`. Page 2 opens via *more below* and adds **WINDOW SIZE** for 20 px arrow nudges and **GROUPS** for `❖` `[`/`]` reordering.*

## Apps Tab

The Apps tab groups your Omarchy app launchers, screenshot and OCR capture tools, universal clipboard shortcuts, push-to-talk dictation, and help bindings.

![Apps tab page 1 showing Omarchy app launchers, capture tools, and universal clipboard keys, with more below for dictation and help on page 2](../../site/assets/tab-custom-apps.png)

***Apps tab, page 1:** lists launchers, capture and OCR tools, and universal clipboard keys. Page 2 opens via *more below* for push-to-talk dictation on hold `R⌥` and help.*

## System Tab

The System tab lists audio, power, network, Bluetooth, input language, and monitor controls. You can hide optional hardware `XF86` media and brightness rows in [Cheatsheet Configuration](configure.md).

![System tab showing system menus and monitor controls](../../site/assets/tab-custom-system.png)

***System tab:** lists audio, power, network, Bluetooth, input language, and monitor controls. With layered rebinds enabled, monitor cycling uses `❖` `⌃` `Pg↑`/`Pg↓`.*
