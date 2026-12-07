---
kind: plan
status: implemented
last_verified: 2026-12-05
---

# Fresh Omarchy 4.6 / RC install and release readiness plan

## Agent Index

- **Kind:** plan
- **Status:** implemented
- **Last verified:** 2026-12-05
- **Read when:** closing the remaining fresh-install, privacy, and end-to-end verification gaps before sharing `ntw.cheatsheet` publicly via `omarchy plugin add`.
- **Search terms:** fresh install, omarchy plugin add, release readiness, apps.json seeding, privacy scrub, gui-sandbox, HeldKeys backoff.

## Goal

Prove that a fresh Omarchy 4.6 / RC user running `omarchy plugin add https://github.com/ntwest/omarchy-cheatsheet.git --enable`—with no `funcoder.app-shortcuts`, no Herdr, no `omarchy-default-agent` configured yet, and stock (or custom) Hyprland bindings—gets a clean, working cheat sheet with zero personal leftovers, full bundled library hits (including reverse-DNS apps), and automated CI + `gui-sandbox` verification.

## Architecture

Changes stay within the established module boundaries documented in [docs/architecture.md](../architecture.md): `helper` (`shortcuts.py`, `agent_lookup.py`), `service` (`service/ShortcutService.qml`), `panel-ui` (`Panel.qml`, `CheatSheet.qml`, `HeldKeys.qml`), `panel-logic` (`RuntimePaths.js`, `WindowChrome.js`), and `tooling` (`scripts/cheatsheet-setup.py`, `verify.sh`). All dependencies remain one-way with no cycles.

## Tech Stack

Qt 6 Quick / Quickshell QML, pure ES/CommonJS (`node:test`), Python 3.12+ stdlib (`ruff`, strict `basedpyright`), Bash (`shellcheck`, `shfmt`), Lua (`HeldKeys.lua`), and Omarchy's `omarchy-plugin-validate` and `gui-sandbox`.

## Global Constraints

- Keep the plugin self-contained with zero symlinks (`omarchy-plugin-validate` rejects symlinks).
- Run desktop Quickshell checks exclusively inside `gui-sandbox` and tear down with `gui-sandbox down`; never touch the owner's live shell.
- Keep `just ci` (`format-check`, `ruff`, `shellcheck`, `eslint`, `qmllint`, strict `basedpyright`, tests, docs, sprawl) green at every step.

## Scope and Parallel Workstreams

### Workstream 1 — Fresh-install runtime correctness (`helper` + `service` + `panel-ui`)

1. **Auto-seed `apps.json` on first run (`shortcuts.py`)**: When `APPS_FILE` does not exist yet, run `scan_desktop` once so reverse-DNS window classes (`Claude`, `kdenlive`, `Pinta`, `papers`, `gnome-disks`, `moonlight`) resolve to their bundled `library/` keys immediately instead of missing and triggering slow lookups.
2. **Resolve helper relative to plugin directory (`RuntimePaths.js` + `service/ShortcutService.qml`)**: Eliminate the `XDG_CONFIG_HOME` vs `omarchy-plugin-add` (`$HOME/.config/omarchy/plugins`) path mismatch by resolving `shortcuts.py` relative to `service/ShortcutService.qml` (`Qt.resolvedUrl("../shortcuts.py")`), while preserving the env/test path override for `tests/runtime.cjs` and `tests/shell-smoke.cjs`.
3. **Consistent `XDG_STATE_HOME` for gaps toggle (`Panel.qml`)**: Read `window-no-gaps.lua` from `prefsDir + "/toggles/hypr/window-no-gaps.lua"` instead of hardcoding `HOME + "/.local/state/..."`.
4. **Actionable unsupported/unset agent error (`agent_lookup.py`)**: Include the list of supported agent CLIs in `resolve_agent()`'s error message, and explicitly name the user's selected `omarchy-default-agent` when it is not yet supported.
5. **Backoff on `HeldKeys.qml` poll failures (`HeldKeys.qml`)**: Stop/back off after consecutive non-zero `hyprctl repl` exits instead of spawning 20 failed processes per second on restricted or older Hyprland sessions.
6. **Honest unbound command hints (`CheatSheet.qml`)**: Do not display hardcoded fake `SUPER CTRL ALT + ...` keycaps in the Cheatsheet commands box when those bindings are absent from Hyprland (keep commands clickable in the guide without misleading keycaps, matching `keepTabKeys`).

### Workstream 2 — Remove personal / machine-specific leftovers (`service`, `shortcuts/`, `integration/`, `tests/`)

1. **Remove hardcoded `omarchy-main` hostname check (`service/ShortcutService.qml`, `WindowChrome.js`, `Panel.qml`, `scripts/cheatsheet-setup.py`)**: Replace `hostname === "omarchy-main"` with an opt-in `hideXf86Keys` boolean preference (default `false`) in `cheatsheet-prefs.json` and `scripts/cheatsheet-setup.py prefs --hide-xf86 true|false`.
2. **Remove personal `shortcuts/` directory**: Repoint `tests/search-words.test.cjs` from `shortcuts/` to `library/`, then remove `shortcuts/` (which contains `/home/ntw/...` paths and is unread by the panel).
3. **Remove or relocate `integration/`**: Archive `integration/machine-configuration.patch` and `integration/prepare-patch.sh` out of the shareable plugin checkout (and drop the stale `integration` module entry from `agent-practice-sprawl.toml`).
4. **Scrub personal paths from test fixtures**: Replace `/mnt/work/projects/omarchy-main` in `tests/test_shortcuts.py` with generic fixture paths.

### Workstream 3 — Fresh-install proofs & CI gates (`verify.sh`, `justfile`, `tests/`, `gui-sandbox`)

1. **Wire `omarchy-plugin-validate` and `lua tests/held-keys.test.lua` into `verify.sh`**: Run both automatically in `just test` / `just ci` (gracefully skipping only if a tool is absent on non-Omarchy hosts, required on Omarchy).
2. **Fresh-profile subprocess smoke test (`tests/test_shortcuts.py`)**: Invoke `shortcuts.py current` as a real subprocess with empty `HOME`/`XDG_CONFIG_HOME`/`XDG_DATA_HOME`, mocked `hyprctl` + `omarchy`, and no Herdr / no agent CLI; prove reverse-DNS bundled hit → `ready`, unknown app with no agent → actionable error, and missing Herdr → clean exit `0`.
3. **Clean clone install test (`tests/install.test.bash`)**: Clone the repo into a clean temporary plugin directory, run `omarchy-plugin-validate`, and verify `shortcuts.py`, `agent_lookup.py`, `shortcut_extractor.py`, and `library/` work with zero symlinks.
4. **Stock Omarchy 4.6 bindings & custom-bindings tests (`tests/desktop-sections.test.cjs`)**: Feed `tests/fixtures/omarchy-default-bindings.json` (191 stock actions, 0 cheatsheet binds) through `groupDesktopBindings` + `buildSections` to assert clean grouping.
5. **Privacy regression check (`verify.sh`)**: Fail if runtime/bundled files contain `/home/ntw` or `omarchy-main`.
6. **Live desktop proof in `gui-sandbox`**: Run `just test-desktop` (`tests/runtime.cjs` + `tests/shell-smoke.cjs`) and a `HeldKeys.lua` live `hyprctl repl` check inside `gui-sandbox`, then tear down `gui-sandbox down`.

## Complexity budget

- No new modules or external dependencies.
- Expected net line change: **negative** (~3,500 lines removed from `shortcuts/` and `integration/`, ~250–350 lines added across `shortcuts.py`, `agent_lookup.py`, `service/ShortcutService.qml`, `HeldKeys.qml`, `CheatSheet.qml`, `WindowChrome.js`, `Panel.qml`, `scripts/cheatsheet-setup.py`, and tests).
- All existing module budgets in `agent-practice-sprawl.toml` (`panel-ui`, `panel-logic`, `service`, `helper`, `extractor`, `tooling`) remain within budget.

## Library search

- Uses only existing Python stdlib, Qt/Quickshell built-ins (`Qt.resolvedUrl`, `FileView`), Node `node:test`, and installed Omarchy CLI (`omarchy-plugin-validate`, `gui-sandbox`). No third-party packages needed.

## Verification

1. `just ci` (`format-check`, `ruff`, `shellcheck`, `eslint`, `qmllint`, strict `basedpyright`, Node/Python/Lua/library/QML/installer/plugin-validate tests, `agent-practice-docs`, `agent-practice-sprawl`).
2. `just test-desktop` inside `gui-sandbox`, followed by `gui-sandbox down`.
3. `python3 -B scripts/cheatsheet-setup.py doctor` exits `0`.
