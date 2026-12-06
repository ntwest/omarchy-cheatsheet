---
kind: archive
status: retired
created_at: "2026-12-03T12:51:28Z"
owner: "agent:claude"
branch: "master"
scope: "cheatsheet-plugin"
worktree: "/mnt/work/projects/omarchy-cheatsheet"
base_commit: "b4105acbb9470a116b35786404b6a80512fcca24"
supersedes: "2026-11-25-160512-bottom-cheat-sheet-columns.md"
handoff_reason: "agent_switch"
host: "claude-code"
created: "2026-12-03"
last_verified: "2026-12-06"
---

# Cheat sheet plugin, search, and the upstream helper

> **Retired — superseded by `docs/handoff/docs/handoff/2026-12-06-125129-marketplace-readiness-and-plugin-release.md`.**

## Goal

Make this repo a shareable Omarchy plugin, `ntw.cheatsheet`, and get the shortcut helper it depends on, funcoder/omarchy-app-shortcuts, ready to send upstream. Plugin setup and search are finished. What remains is preparing the helper's commits for an upstream PR, clearing personal files before the repo can go public, and the deferred search fixes the owner may want.

## Done

All of this is committed on `master` and nothing is pushed.

- `c7e3e56` holds the earlier reorganization, including the bottom-sheet column work from the previous handoff, and drops the side-panel host.
- `1f76fe6` makes the repo installable with `omarchy plugin add`:
  - `CLAUDE.md` is a plain file containing `@AGENTS.md`, because `omarchy-plugin-validate` refuses symlinks.
  - An MIT `LICENSE` was added.
  - The README covers the install steps and suggested bindings.
  - The helper start failure now shows "Could not start the shortcut helper. Is funcoder.app-shortcuts installed?".
  - The personal Moonlight label is gone.
  - Two Groups rows merged into "Focus grouped window left / right".
  - The manifest is at 1.1.0.
- `935976b`, `a00c469`, `58e991e`, `b45baed` and `b4105ac` build search:
  - The search code is in `Search.js`.
  - `SearchWords.json` holds words for all 191 stock bindings.
  - `scripts/stock-bindings` regenerates `tests/fixtures/omarchy-default-bindings.json`.
  - The search field lives in `CheatSheet.qml`. `Panel.qml` takes exclusive keyboard focus only while searching.
  - The plan, with its "Choices made while building" section, is `docs/plans/2026-12-01-cheatsheet-search.md`.
- Config repo `/mnt/work/projects/machine-configuration-omarchy-main` has commits `38bf101`, `e67279e` and `b92ee2c`. They contain the rebinds, the "Turn monitor back on" rename, and `SUPER + CTRL + ALT + SLASH` → `omarchy-shell shell call ntw.cheatsheet toggleSearch '{}'`. The binding is live in `~/.config/hypr/bindings.lua`.
- On 2026-12-03, `omarchy-shell shell call ntw.cheatsheet status '{}'` returned version 1.1.0 with a `searching` field. The live shell already runs the search build.
- Verified in gui-sandbox: 101 Node tests, 41 qmltestrunner tests, the runtime suite, the installer checks and `tests/shell-smoke.cjs` all pass.

## Not yet done

1. **Prepare the helper's upstream PR.** The owner must approve before anything is pushed or opened on GitHub. The helper checkout is `~/.config/omarchy/plugins/funcoder.app-shortcuts`. It is on branch `ntw`, 7 commits ahead of upstream main `80fec26`:
   - `0d2d95e` multi-key parsing
   - `1796ee2` multiplexer layer
   - `b14308a` layers as tabs
   - `e8a7b2e` terminal emulator layer
   - `06f3353` Herdr foreground group leader
   - `84cbcec` Herdr cache metadata
   - `373e8b2` asks Herdr for the window client's selected pane

   The first six work with stock Herdr 0.9.5. `373e8b2` runs `~/.local/bin/herdr-desktop-pane`, a personal script that calls `herdr client info --pid … --start-time …`. That command exists only in the owner's fork, `0.9.5-local.client-origin.1`.

   The fix proposed to the owner, not yet approved: use `herdr-desktop-pane` when it is installed. Otherwise fall back to stock `herdr pane process-info`, which reads the server's focused pane. That is correct when one terminal window is attached to the Herdr server. It can be wrong when two windows, or a remote client, share the server. Ask the owner before changing `373e8b2`.

   Patch copies are in `/mnt/work/projects/machine-configuration-omarchy-main/patches/funcoder-app-shortcuts/`. Refresh them if the commits change.

2. **Before the repo goes public.** The owner decides whether and when. The JSON files in `shortcuts/` describe the owner's own Herdr and Yazi keys and contain `/home/ntw/...` paths. The panel does not read them. Move them out or strip them first. `ShortcutTransforms.js:80-83` names the owner's `herdr-foot` and `herdr-kitty` window classes. That is harmless for other people, but personal.

3. **Deferred search fixes.** Each is minor. The owner has not asked for any of them.
   - An exact entry in `SearchWords.local.json` hides the shipped `*` prefix words for that family.
   - `SearchWords.local.json` has several problems:
     - Errors in it are silent.
     - The file isn't watched, and loading it doesn't rebuild the sheet.
     - It lives in the plugin folder, so a reinstall removes it.
   - Each keystroke re-indexes every row.
   - Exclusive focus keeps typing in the search field after clicking into an app, until Esc.
   - `scripts/stock-bindings` skips bind forms it cannot read, with no warning.
   - `g g` does not match "g then g".

4. **Leftover folder.** `/home/ntw/.config/omarchy/plugins/ntw.cheatsheet.backup.XhkbZVDB` is from 20 October. Ask the owner before deleting it.

## Failed approaches

- A symlinked `CLAUDE.md` fails `omarchy-plugin-validate`. Keep it a plain file.
- The plan's single "Other matches" result section split subgroups such as Adjust Width. Instead, rows that match only through section names or search words stay in their own section. A section where every row matched that way is titled "Related" and moved to the end.
- Running `./verify.sh` through the plugin symlink fails the installer check. Run it from `/mnt/work/projects/omarchy-cheatsheet`.

## Key decisions

- This repo is the single plugin repo. Its remote is `https://github.com/ntwest/omarchy-cheatsheet.git`, which is private. Locally the plugin is a symlink made by `./install.sh`, not an `omarchy plugin add` clone.
- The plugin itself needs only stock Herdr. It subscribes to `workspace.focused`, `tab.focused`, `pane.focused`, `pane.agent_detected` and `pane.exited`, and runs `herdr api snapshot`. All of these were checked against the v0.9.5 tag in `/mnt/work/projects/herdr`. A missing Herdr socket does not block the panel.
- The search key is Super+Ctrl+Alt+/. It searches every tab and opens the sheet if it is closed.
- A modifier in the query makes key names share one chord, so `shift ins` needs Shift+Insert.

## Current state

- `master` is at `b4105ac` and the tree is clean apart from untracked `.grok/` and `.superpowers/`.
- No worktrees or feature branches remain.
- The helper is on `ntw` at `373e8b2`.
- An empty Herdr workspace labelled `omarchy-cheatsheet`, `wE4`, was opened for the next session.

## Pointers

- `README.md`: install, Search and Check sections
- `ROADMAP.md`
- `docs/plans/2026-12-01-cheatsheet-search.md`
- `Search.js`, `SearchWords.json`, `scripts/stock-bindings`
- `service/ShortcutService.qml`: Herdr socket and snapshot
- `ShortcutTransforms.js`
- `shortcuts/`
- `~/.config/omarchy/plugins/funcoder.app-shortcuts/shortcuts.py`: `herdr_pane_command` near line 492
- `~/.local/bin/herdr-desktop-pane`
- `/mnt/work/projects/machine-configuration-omarchy-main/patches/funcoder-app-shortcuts/README.md`

## Resume steps

1. Read `AGENTS.md`, then run `git log --oneline -8` and `git status`.
2. In the helper checkout, run `git log --oneline origin/main..ntw` and read `herdr_pane_command`.
3. Ask the owner which of these to take on:
   - the stock-Herdr fallback for `373e8b2`
   - moving `shortcuts/` out before going public
   - any of the deferred search fixes
4. For code changes, write the failing test first. The helper's tests are in `tests/test_shortcuts.py`. This repo's gate is `just test` or `./verify.sh`.

## Setup & warnings

- Run desktop tests with `gui-sandbox` and never on the owner's screen. Run `gui-sandbox down` afterwards.
- Ask before any GitHub action: push, PR, or changing repo visibility.
- Use `pkexec-queued` for root, never `sudo`.
- Do not restart the owner's shell unasked.
- `tests/shell-smoke.cjs` needs a desktop session. Run it with `node --test tests/shell-smoke.cjs` inside gui-sandbox.
