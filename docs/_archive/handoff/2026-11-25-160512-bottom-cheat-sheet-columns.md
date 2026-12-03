---
kind: archive
status: retired
created_at: "2026-11-25T16:05:12Z"
owner: "agent:grok"
branch: "master"
scope: "bottom-cheat-sheet"
worktree: "/mnt/work/projects/omarchy-cheatsheet"
base_commit: "523355a6d9dfa899d067f626e7ecee25685461a5"
handoff_reason: "user_requested"
host: "grok"
created: "2026-11-25"
last_verified: "2026-12-03"
---

# Bottom cheat sheet columns

> **Retired — superseded by `docs/handoff/2026-12-03-125128-plugin-search-and-upstream-helper.md`.**

## Goal

Make the bottom-docked desktop cheat sheet show the window-gaps shortcut without a hidden next page, and keep the labels readable when window gaps toggle.

The owner pressed Super+Shift+Backspace by accident. That Omarchy binding runs `omarchy-hyprland-window-gaps-toggle`, which sets gaps, border size, and corner rounding to zero. The binding is in `omarchy menu keybindings --print` as `SUPER SHIFT + BACKSPACE → Toggle window gaps`. It was not obvious on the cheat sheet because it sat on the next page. The owner then asked for four things: fill the empty space on the right, show that more rows sit below, shorten the text where it can be shorter, and stop the text overlapping when gaps toggle. The sheet was docked on the bottom.

## Done

The uncommitted working tree packs the top and bottom sheets into columns that fill the width. A section continues in the next column instead of jumping to a new page while space remains. `Toggle window gaps` displays as `Window gaps` in the Layout column. On a 1880px-wide sheet with 18px rows, that row is on page 1 and later rows still need a second page.

A `more below` chip sits at the bottom right when another page exists. It shows the page-down key. A click calls page down. Super+Shift+Page Down still pages.

Display labels are shortened after grouping. Grouping still uses the full action strings, so key lookup for the sheet's own hints is unchanged. Examples: `Width a little`, `Height`, `Sheet: page down`, `Square one window`, `Transparency`. Section titles become Focus, Groups, Workspaces, Layout, Apps, Capture, System, and Other.

Bottom and top rows stay on one line and clip instead of wrapping. When the sheet height changes, paging snaps to a page boundary. That is the fix for the overlap the owner saw after toggling gaps.

`./verify.sh` passed from `/mnt/work/projects/omarchy-cheatsheet`: 48 node tests, 36 QML tests, and the installer check. `./verify.sh --desktop` was not run. Nobody looked at the live panel.

## Not yet done

The layout is not committed. The live Omarchy shell may still be showing the previous QML until it reloads the plugin. The dock edge is memory only. A reload starts on the right edge. Super+Ctrl+Shift+K cycles right, then top, then bottom.

The owner has not confirmed the live bottom sheet. Check that columns fill the width, `Window gaps` is on the first page, the more-below chip appears, the short labels read clearly, and toggling gaps does not overlap text.

`hyprctl monitors` in the writing session reported one output named FALLBACK at 1920x1080. Do not treat that as the owner's real monitor layout until you check again.

## Failed approaches

Binding each section's width to the inner Flow's `childrenRect` left unused space on the right. A section that did not fit the remainder moved entirely onto the next page, which is why `Toggle window gaps` required page down.

Letting horizontal rows wrap made a gap toggle resize the sheet and draw one row's text over the next. Single-line rows avoid that.

Running `./verify.sh` through the symlink `/home/ntw/.config/omarchy/plugins/ntw.cheatsheet` fails the installer check. `pwd` stays on the symlink and `readlink -f` resolves to `/mnt/work/projects/omarchy-cheatsheet`. Run the check from the real checkout.

## Key decisions

Keep the code changes uncommitted until the owner asks for a commit. This handoff commit contains only the handoff.

Shorten labels in `DisplayLabels.js` after `buildSections`. Do not change the collapse tests' full action strings.

Use one measured row height for the bottom and top sheets. Reserve about 22px at the bottom of a page only when a second page exists, so the chip does not cover the last row.

Do not restart `omarchy-shell` unless the owner asks. Saving under the plugin directory is supposed to reload plugin code. If the sheet does not change, close and open it with Super+Shift+K before doing anything stronger.

## Current state

`master` is `523355a6d9dfa899d067f626e7ecee25685461a5`. The working tree is dirty on top of that commit.

Modified: `CheatSheet.qml`, `ShortcutRow.qml`, `install.sh`, `tests/qml/tst_ShortcutRow.qml`, `tests/runtime/shell.qml`.

Untracked: `ColumnPages.js`, `DisplayLabels.js`, `tests/column-pages.test.cjs`, `tests/display-labels.test.cjs`.

`install.sh` now requires `ColumnPages.js` and `DisplayLabels.js` in its file list.

The installed plugin path is a symlink: `/home/ntw/.config/omarchy/plugins/ntw.cheatsheet` points at `/mnt/work/projects/omarchy-cheatsheet`. There is no `DOCGRAPH.md` in this repo. This is the first handoff. No predecessor was retired.

The writing session did not run inside a Herdr pane. The fresh gx-yolo session is a new Herdr workspace for this checkout. It has no transcript from the writing session.

## Pointers

- `CheatSheet.qml`
- `ColumnPages.js`
- `DisplayLabels.js`
- `ShortcutRow.qml`
- `Panel.qml`
- `install.sh`
- `tests/column-pages.test.cjs`
- `tests/display-labels.test.cjs`
- `tests/qml/tst_ShortcutRow.qml`
- `tests/runtime/shell.qml`
- `/home/ntw/.config/hypr/bindings.lua`
- `/usr/share/omarchy/default/hypr/bindings/utilities.lua`
- `/usr/share/omarchy/bin/omarchy-hyprland-window-gaps-toggle`

## Resume steps

1. Use the `agent-practice-docs:pickup-handoff` skill for scope `bottom-cheat-sheet` in worktree `/mnt/work/projects/omarchy-cheatsheet`. Read this file. Do not read or resume the Grok session that wrote it.
2. Check `git status` and `git rev-parse HEAD`. Expect the dirty layout files listed above. Expect commit drift to be handoff-landing only if the only new commit is this handoff.
3. Write the plan for checking the live bottom sheet and for any fix that check requires. Name the files you would touch.
4. Stop and wait for the owner. Do not edit files, commit, restart the shell, toggle the live sheet, or cycle its edge.

## Setup & warnings

Super+Shift+Backspace toggles window gaps and removes borders. Super+Shift+K toggles the cheat sheet. Super+Shift+Page Down and Super+Shift+Page Up page it. Super+Ctrl+Shift+K cycles the dock edge.

The receiving session was started with Herdr `--always-approve` because the owner asked for gx-yolo. That approval does not authorize a shell restart, a commit of the layout, or a change to the live desktop before the owner answers the plan.
