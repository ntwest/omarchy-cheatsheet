---
kind: handoff
status: "active"
created: "2026-12-06"
created_at: "2026-12-06T12:51:29Z"
owner: agent:antigravity
branch: master
scope: marketplace-readiness
worktree: /mnt/work/projects/omarchy-cheatsheet
base_commit: "88f1a5c763be1d0c20526b4c290383775003fb73"
supersedes: "2026-12-03-125128-plugin-search-and-upstream-helper.md"
handoff_reason: session_end
host: antigravity-cli
---

# Self-contained plugin, Omarchy 4.6 library, strict CI, and marketplace readiness

## Goal

Finish the last few pre-marketplace fixes on `ntw.cheatsheet`, verify without local machine customizations, and prepare `https://github.com/ntwest/omarchy-cheatsheet` for publication to `omacom/omarchy-plugin-marketplace` (`plugins.omarchy.org`).

## Done

Both commits are pushed to `origin/master` (`b24cf50`, `88f1a5c`):

- **Self-contained plugin (dropped `funcoder.app-shortcuts` runtime dep)**:
  - Vendored `shortcuts.py`, split out `agent_lookup.py`, added MIT attribution in `THIRD_PARTY_NOTICES.md`, switched data storage to `$XDG_DATA_HOME/omarchy-cheatsheet` with legacy `source: user` read fallback from `funcoder-app-shortcuts`.
  - Resolved `shortcuts.py` relative to `service/ShortcutService.qml` (`Qt.resolvedUrl("../shortcuts.py")`), avoiding the `XDG_CONFIG_HOME` vs `omarchy-plugin-add` mismatch.
  - Auto-seeds `apps.json` via `scan_desktop` on first run so reverse-DNS apps hit bundled `library/` immediately.
- **Deterministic extractor & Omarchy default system agent**:
  - Built `shortcut_extractor.py` (Qt/QML/ELF, GTK `.ui`/`.gresource`/accels, KDE KXMLGUI/`*rc`, TOML/JSON/INI/YAML/Lua configs, package docs, man pages, `--help`) + 19 unit tests.
  - `agent_lookup.py` follows `omarchy-default-agent` across 11 supported CLIs with 2-pass grounded lookup (no unrestricted yolo flags on Pass 2, `windowTitle` omitted on Pass 2, unique temp files in `write_json`).
- **Omarchy 4.6 / `quattro` bundled `library/` (80 files) & skills**:
  - Generated 34 new verified default GUI/TUI/web app files, trimmed 3 over-limit legacy files, and deep-reviewed all 80 files (fixing inaccurate Foot bindings, browser-colliding web chords, LibreOffice Draw/Nautilus/Herdr/Lazygit issues).
  - Canonical upgraded skills in `skills/organizing-an-unknown-app/SKILL.md` and `skills/resolving-apps-within-apps/SKILL.md` (`~/.gemini/config/skills/` symlinks updated); built `scripts/check-shortcuts.py` wired into `verify.sh`.
- **Panel UX & customization tooling**:
  - Orientation-aware resize (`widen`/`narrow`/`adjustSize`: width on L/R, height on T/B) with separate persisted prefs in `~/.local/state/omarchy/cheatsheet-prefs.json`.
  - Sticky `keepSelectedTab` option (`TabMemory.resolveTabIndex` + explicit `pinnedTabKey` so empty fallback never sticks), horizontal `appContext` moved to right of app tabs, wider tab cap (`260px` horizontal / `200px` rail), tab-ordered search, `Dictation` section on **System** (only shown when dictation bindings exist), `HeldKeys.qml` failure backoff, and opt-in `hideXf86Keys` pref (replacing hardcoded `omarchy-main` check).
  - Built `scripts/cheatsheet-setup.py` (`bindings`, `override`, `prefs`, `doctor`) + 12 unit tests.
- **Strict CI, architecture docs, privacy scrub & live desktop proof**:
  - Added `pyproject.toml` (strict `ruff` + strict `basedpyright`: 0 errors/warnings/notes), `.qmllint.ini`, `just format`/`lint`/`typecheck`, `lua tests/held-keys.test.lua`, `omarchy-plugin-validate`, clean-clone install check, stock Omarchy 4.6 bindings test, and privacy grep in `verify.sh`.
  - Removed personal `shortcuts/` and `integration/` directories; cleaned up 5 old worktrees, 3 old branches, `.grok/`, and `.superpowers/`.
  - Split `agent-practice-sprawl.toml` into `panel-ui`, `panel-logic`, `helper`, `extractor`, `service`, `tooling`.
  - Documented `docs/architecture.md`, PlantUML/SVG diagrams in `docs/diagrams/`, ADRs `0001`–`0003`, `docs/customizing-hotkeys.md`, and `docs/marketplace-release.md`.
  - Verified `just ci` (PASS) and live `gui-sandbox` desktop proof (`tests/runtime.cjs` 37/37, `tests/shell-smoke.cjs`, live `HeldKeys.lua` via `hyprctl repl`, `gui-sandbox down`).
- **Polkit audit**: Confirmed zero runtime Polkit/`pkexec`/`sudo`/`ssh`/`git` surface; local `omarchy-auth-prompts` customizations do not affect the plugin.
- **Sibling session started**: Launched `apb-linters` (`ag-yolo`) in Herdr workspace `wCC` (`agent-practice-builds`, tab `language-linters`, pane `wCC:pE`) to add language-specific linter setup skills there.

## Not yet done (Pre-Marketplace P0/P1 items)

1. **Fix `scripts/cheatsheet-setup.py` stock Omarchy collision & label mismatch (P0)**:
   - `SUPER + CTRL + ALT + T` collides with `/usr/share/omarchy/default/hypr/bindings/utilities.lua:108` (`Show time`). Pick a free key (verified against `/usr/share/omarchy/default/hypr/bindings/*.lua`) so `cheatsheet-setup.py bindings --apply` succeeds on stock Omarchy without `--force`.
   - Unify `"Cheat sheet: keep selected tab"` (`scripts/cheatsheet-setup.py:115`) with `"Cheat sheet: keep tab"` (`CheatSheet.qml:389`).
2. **Update `README.md` for marketplace `SUBMISSION.md` requirements (P0)**:
   - Add explicit **Removal** instructions (`omarchy plugin remove ntw.cheatsheet` + optional cleanup of `bindings.lua`, `~/.local/state/omarchy/cheatsheet-prefs.json`, `~/.local/share/omarchy-cheatsheet/`).
   - Add a concise **Dependencies** summary (`omarchy-shell`/Quickshell, `python3`, `hyprctl`/Hyprland 0.56+, optional `herdr`, optional `omarchy-default-agent`).
   - Mention `scripts/cheatsheet-setup.py` (`bindings --apply`, `override`, `prefs`, `doctor`) and include the `keepTab` binding in the manual snippet / fallback table.
3. **Guard `relookup()` against blanking/overwriting `bundled` or `user` entries (P1)**:
   - In `CheatSheet.qml:461-464` / `service/ShortcutService.qml:128-140`, skip right-click `relookup` when `source === "bundled" || source === "user"` (or prevent `--force` from overwriting non-bundled `"source": "user"` overrides unexpectedly).
4. **Fix `herdr_observer_pane()` path (`shortcuts.py:827-832`) (P1)**:
   - Resolve `scripts/cheatsheet-herdr` via `Path(__file__).resolve().parent / "scripts/cheatsheet-herdr"` instead of `XDG_CONFIG_HOME`, so it works under `omarchy-plugin-add` even when `XDG_CONFIG_HOME != ~/.config`.
5. **Optional polish before submission**:
   - Check remaining hardcoded fallback keycaps in `CheatSheet.qml:375-387` (`toggleKeys`, `switchKeys`, `cycleEdgeKeys`, `chordKeys`, `groupKeys`, `highlightKeys`, `helpKeys`) vs `tests/runtime/shell.qml`.
   - Make `scripts/cheatsheet-setup.py doctor` also note active legacy overrides in `~/.local/share/funcoder-app-shortcuts/shortcuts/`.
   - Capture a root `preview.png` screenshot (`<= 50 MB`) for the marketplace card.
   - Owner-gated actions (ask before executing): flip `ntwest/omarchy-cheatsheet` from Private → Public, and open the **Submit a plugin** issue on `omacom/omarchy-plugin-marketplace`.

## Local customizations to test without

When proving fresh-user behavior on `omarchy-main`, isolate from:

- `~/.local/share/funcoder-app-shortcuts/shortcuts/` (9 legacy `"source": "user"` files that shadow `library/` locally).
- `/usr/local/bin/herdr` (`0.9.5-local.client-origin.1`) and `~/.local/bin/herdr-desktop-pane` (bypasses stock `herdr 0.9.5` observer/server fallback).
- `~/.config/omarchy/defaults/agent` (`claude`) and 13 cached lookups in `~/.local/share/omarchy-cheatsheet/shortcuts/`.
- `~/.config/hypr/bindings.lua` + `shared-keyboard.lua` (which unbind stock keys and add `Zoom out`).

## Current state

- `master` is at `88f1a5c` (matching `origin/master`), clean working tree except this handoff and `docs/marketplace-release.md`.
- Single worktree `/mnt/work/projects/omarchy-cheatsheet`, single branch `master`.
- `omarchy-plugin-validate .` passes (exit `0`).

## Pointers

- `docs/marketplace-release.md` — full marketplace requirements, Polkit boundary, and submission steps
- `docs/architecture.md`, `docs/diagrams/README.md`, `docs/decisions/0001..0003`
- `docs/customizing-hotkeys.md` — defaults-first + layered `SUPER`/`Ctrl+Alt`/`Ctrl+Space` workflow
- `scripts/cheatsheet-setup.py:30, 113-117, 1051-1088`
- `CheatSheet.qml:375-389, 461-464`
- `shortcuts.py:827-832, 2137-2144`

## Resume steps

1. Read `AGENTS.md` and `docs/marketplace-release.md`, then run `git status` and `git log --oneline -5`.
2. Fix the 4 P0/P1 items above (`scripts/cheatsheet-setup.py` `T` collision + `keep tab` label, `README.md` removal/dependencies/setup CLI, `relookup()` guard, `herdr_observer_pane()` path).
3. Run `just ci`, plus `just test-desktop` inside `gui-sandbox` (with a `foot` window launched so `ToplevelManager.activeToplevel` is non-null, then `gui-sandbox down`).
4. Ask the owner before capturing `preview.png`, flipping the repo public, or opening the `omacom/omarchy-plugin-marketplace` submission issue.
