---
kind: plan
status: active
last_verified: 2026-12-16
---

# Panel roadmap

## Goal

Keep “Window gaps” easy to find on page one of the collapsed, guided bottom Desktop sheet. Initial work reported it on page one without live inspection; automated headless checks now cover the rendered viewport and dock chrome changes, leaving live confirmation on the owner's display.

## Architecture

The shortcut helper supplies the bindings. The panel groups them, shortens their display labels, then packs the columns. The [column test](../tests/column-pages.test.cjs) checks that “Window gaps” belongs to Layout. It does not measure the rendered row or assert its page. The [runtime paging test](../tests/runtime/shell.qml) checks scrolling and clickable hints with generated sections.

## Tech Stack

The panel uses Qt Quick in Quickshell. Node tests cover the JavaScript layout logic. Qt tests can check row positions inside the rendered viewport.

## Next checks

1. **Completed in automated tests (`8460e4e`, `ef98380`):** [tests/runtime/shell.qml](../tests/runtime/shell.qml) now exercises the collapsed, guided bottom sheet with the [Desktop bindings fixture](../tests/fixtures/desktop-bindings.json) at 1880 px width (measuring a 1880 × 201 px fixed viewport on headless Sway, 10 px monospace text, and a 22.45 px “Window gaps” row on page one), verifies docking across changing `windowGaps` and `windowBorder` values with no row overlap and working page-down/page-up navigation, and checks that the Herdr footer stays clear of shortcut rows.
2. **Still open:** Confirm the bottom sheet visually on the owner's display.

## Search

Search is built. The [README](../README.md) summarizes it. Fresh-install readiness and verification are covered by the test suite and `docs/marketplace-release.md`.

## Completed follow-ups

- **Single Customize with Agent chord (`81b38a0`):** Consolidated `❖ ⌃ ⌥ U` (`updateAppKeys`) and `❖ ⌃ ⌥ ⇧ U` (`customizeWithAgent`) into a single `❖ ⌃ ⌥ U` binding across `scripts/setup_bindings.py`, `docs/manual/`, and `site/`.
- **Runtime default bindings (`18713f5`):** Added `ui/RuntimeBindings.qml` and `scripts/runtime_bindings.py` to register non-conflicting default `SUPER + CTRL + ALT` bindings in the active Hyprland Lua session when `keepLoaded: true` (checking `hyprctl binds` for collisions, re-applying on `configreloaded`, and removing handles on panel unload) without editing `~/.config/hypr/`. `cheatsheet-keyboard.lua` and **Cheatsheet Configuration** remain the persistent dotfile override layer for custom prefixes, dock bindings, or opt-in `Super+K` / layered rebinds.

## Global Constraints

This repository is a self-contained shareable plugin installed with `omarchy plugin add`, bundling `helper/shortcuts.py`, `helper/shortcut_extractor.py`, `library/`, `scripts/check-shortcuts.py`, and `skills/`. Making the GitHub repository public remains the owner's decision. Run desktop checks in the sandbox and leave the owner's shell running.
