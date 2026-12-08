---
kind: plan
status: active
last_verified: 2026-12-05
---

# Panel roadmap

## Goal

Make “Window gaps” easy to find on the bottom Desktop sheet. Next, check where the row lands. The [November 25 handoff](_archive/handoff/2026-11-25-160512-bottom-cheat-sheet-columns.md) reports it on page one with a sheet width of 1880 pixels and a row height of 18 pixels. It also records that nobody inspected the live panel.

## Architecture

The shortcut helper supplies the bindings. The panel groups them, shortens their display labels, then packs the columns. The [column test](../tests/column-pages.test.cjs) checks that “Window gaps” belongs to Layout. It does not measure the rendered row or assert its page. The [runtime paging test](../tests/runtime/shell.qml) checks scrolling and clickable hints with generated sections.

## Tech Stack

The panel uses Qt Quick in Quickshell. Node tests cover the JavaScript layout logic. Qt tests can check row positions inside the rendered viewport.

## Next checks

1. Extend the runtime paging test with the [Desktop bindings fixture](../tests/fixtures/desktop-bindings.json). Start collapsed, with the guide visible, on the bottom edge. Set the sheet width to 1880 pixels. Record the actual viewport height, font, and row height so another maintainer can repeat the check. Pass when the entire “Window gaps” row is visible before scrolling and “more below” leads to the remaining rows.
2. Extend the runtime docking test to open the panel with `panel.open('{"edge":"bottom"}')`. After the initial chrome read, set all four `windowGaps` values to 10 pixels and `windowBorder` to 2 pixels. Then set both to zero and restore them. At each size, check row bounds for overlap, confirm that the hint leaves the last row visible, and page down and back to the start. Run these assertions with the [sandbox desktop suite](extraction.md#work-in-this-checkout).
3. Keep the regression test. If either check fails, fix the measured cause in column packing, row sizing, or paging. Then repeat both checks. Run `just ci`, `just test-lua`, and the sandbox desktop suite. Leave confirmation on the owner's display open until the owner has seen the bottom sheet.

## Search

Search is built. The [README](../README.md) summarizes it, and the [search plan](plans/2026-12-01-cheatsheet-search.md) records the design and the choices made while building it. Fresh-install readiness and verification are tracked in [Fresh Omarchy 4.6 / RC install plan](plans/2026-12-05-fresh-omarchy-install-gaps.md).

## Follow-ups

- Consolidate the duplicate `❖ ⌃ ⌥ U` (`updateAppKeys`) and `❖ ⌃ ⌥ ⇧ U` (`customizeWithAgent`) bindings into a single binding (preferring `❖ ⌃ ⌥ U` for **Customize with Agent**) across `scripts/cheatsheet-setup.py`, `ui/CheatSheet.qml`, and `docs/manual/use.md`.
- Adopt a hybrid keybinding setup: register non-conflicting default `Super+Ctrl+Alt+...` bindings at runtime via `keepLoaded: true` and `hyprctl eval` (checking `hyprctl binds` first, re-applying on `configreloaded`, and unbinding on plugin unload) so `omarchy plugin add ... --enable` works out of the box with zero `~/.config/hypr/` edits and automatic cleanup on `omarchy plugin remove`. Keep `cheatsheet-keyboard.lua` and **Cheatsheet Configuration** as the persistent dotfile override layer for users who want bindings in `~/.config/hypr/` or opt-in `Super+K` / Omarchy rebinds. Never steal `Super+K` or any already-bound user or Omarchy key at runtime.

## Global Constraints

This repository is a self-contained shareable plugin installed with `omarchy plugin add`, bundling `helper/shortcuts.py`, `helper/shortcut_extractor.py`, `library/`, `scripts/check-shortcuts.py`, and `skills/`. Making the GitHub repository public remains the owner's decision. Run desktop checks in the sandbox and leave the owner's shell running.
