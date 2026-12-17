---
kind: architecture
status: active
last_verified: 2026-12-07
---

# Omarchy Cheat Sheet architecture

## Agent Index

- **Kind:** architecture
- **Status:** active
- **Last verified:** 2026-12-07
- **Read when:** understanding how `ntw.cheatsheet` works end-to-end, checking module boundaries (`panel-ui`, `panel-logic`, `service`, `helper`, `extractor`), tracing focused-window resolution or unknown-app lookups, or inspecting storage paths and external interfaces.
- **Search terms:** architecture, module boundaries, panel-ui, panel-logic, service, helper, extractor, data flow, helper/shortcuts.py, helper/agent_lookup.py, helper/shortcut_extractor.py, cheatsheet-prefs.json, omarchy-default-agent, Herdr, Hyprland.

## System overview

`ntw.cheatsheet` is a self-contained Omarchy Quickshell panel plugin (`manifest.json` entry point `Panel.qml`, `keepLoaded: true`) that renders keyboard shortcuts for the currently focused window alongside global Hyprland/Omarchy bindings. The panel does not own focus detection or app research; it delegates window identification, nested-layer discovery, storage reads, and unknown-app lookups to its bundled Python helper (`helper/shortcuts.py`), keeping QML focused on layout, rendering, and user interaction.

![System Context — Omarchy Cheat Sheet](diagrams/context.svg)

*Text alternative ([context.puml](diagrams/context.puml)):* The Omarchy desktop user interacts with the `ntw.cheatsheet` plugin via hotkeys and pointer while their target app keeps keyboard focus (except during live search). Omarchy Shell hosts `Panel.qml`, dispatches IPC calls, and supplies desktop bindings via `omarchy menu keybindings --print`. The plugin queries Hyprland for the active window, outer gaps/borders, and held XKB keycodes; optionally subscribes to Herdr's Unix socket for terminal pane focus changes; inspects local apps (`/proc`, `.desktop`, Arch packages, UI resources, configs, docs); and invokes the system agent selected by `omarchy-default-agent` to organize grounded shortcuts for unknown apps. See [the diagram index](diagrams/README.md) for all architecture pictures.

## Module boundaries

The codebase is split into five runtime modules (matching the boundaries enforced in `agent-practice-sprawl.toml`), plus `tooling` (`install.sh`, `setup`, `verify.sh`, `scripts/clean-build-scratch`, `scripts/cheatsheet-setup.py`).

![Container View — Omarchy Cheat Sheet](diagrams/container.svg)

*Text alternative ([container.puml](diagrams/container.puml)):* Inside `ntw.cheatsheet`, `Panel UI & Logic` (`*.qml`, `*.js`, `HeldKeys.lua`) renders the docked layer-shell card, reads/writes `cheatsheet-prefs.json`, queries Hyprland chrome/held keys, and consumes snapshots from `Shortcut Service` (`service/ShortcutService.qml`, `service/HelperRequest.qml`). `Shortcut Service` watches `ToplevelManager` and Herdr's Unix socket and runs bounded subprocesses against `Shortcut Helper` (`helper/shortcuts.py`, `helper/agent_lookup.py`). `Shortcut Helper` resolves the active window and nested layers, reads `Shortcut & Prefs Storage` (user overrides, legacy user overrides, bundled `library/`, cached lookups), delegates deterministic local evidence collection to `Shortcut Extractor` (`helper/shortcut_extractor.py`), and calls `Omarchy Default Agent` for two-pass grounded lookups.

| Module | Source files | Owns | Does not own |
| --- | --- | --- | --- |
| `panel-ui` | `Panel.qml`, `ui/CheatSheet.qml`, `ui/ConfigureMenu.qml`, `ui/ShortcutRow.qml`, `ui/KeyCombo.qml`, `ui/KeyLegend.qml`, `ui/HeldKeys.qml`, `ui/HeldKeys.lua` | Layer-shell docking on all four edges, IPC entry points, card layout/scrolling, configuration menu, search field focus, preference persistence (`FileView`), and Hyprland held-key highlighting. | Window/process inspection, shortcut storage precedence, or agent CLI invocation. |
| `panel-logic` | `lib/WindowChrome.js`, `lib/ShortcutTransforms.js`, `lib/DisplayLabels.js`, `lib/Search.js`, `lib/TabMemory.js`, `lib/ColumnPages.js`, `lib/ViewportPaging.js`, `lib/HelperResponse.js`, `lib/RuntimePaths.js`, `lib/ManualLinks.js`, `lib/HyprctlLua.js` | Pure JavaScript logic shared by QML and Node unit tests: sizing/prefs serialization, chord formatting/collapsing, desktop grouping, tiered tab-ordered search, session tab memory, column/viewport paging, manual/docs links, Hyprland Lua command parsing, and helper JSON parsing. | Subprocess execution, filesystem I/O, or QML scene objects. |
| `service` | `service/ShortcutService.qml`, `service/HelperRequest.qml`, `service/qmldir` | Singleton refresh pipeline: debounced focus/Herdr triggers, single-flight bounded subprocesses (15 s helper timeout, 2 s Herdr snapshot fallback), generation-stamped snapshots, `relookup`, `interactiveUpdate`, `interactiveCustomize`, and 2 s polling while any layer is `pending`. | Shortcut rendering, tab UI state, or app extraction logic. |
| `helper` | `helper/shortcuts.py`, `helper/agent_lookup.py` | CLI (`current`, `show`, `lookup`, `interactive-update`, `interactive-customize`, `sync`, `list`), focused-window & nested-layer resolution (`app_chain`), storage precedence (`read_entry`), user-triggered lookups with `flock`, `omarchy-default-agent` resolution, and two-pass agent execution. | Low-level Qt/GTK/KDE/ELF/package parsing (delegated to `extractor`) or QML rendering. |
| `extractor` | `helper/shortcut_extractor.py`, `scripts/check-shortcuts.py` | Deterministic read-only extraction of local shortcut evidence (desktop entries, `pacman`, Qt/QML & ELF binaries, GTK `.ui`/`.gresource`/accels, KDE KXMLGUI, config files with secret filtering, man pages, `--help`, package docs) and schema/quality validation of shortcut JSON files. | LLM/agent calls, background locking, or runtime window focus. |

## Runtime data flow

### 1. Focus & pane tracking (`service` → `helper`)

1. `ShortcutService.qml` activates only while at least one renderer (`CheatSheet.qml`) is visible (`setActive(client, true)`).
2. Focus changes arrive from two sources:
   - Wayland `ToplevelManager.activeToplevelChanged` (window switches).
   - Herdr's Unix socket (`events.subscribe` for `workspace.focused`, `tab.focused`, `pane.focused`, `pane.agent_detected`, `pane.exited`), which catches in-terminal switches that Hyprland does not see.
3. Both triggers increment `contextGeneration` and restart a 250 ms `focusDebounce` timer. Overlapping refreshes are queued (`refreshQueued`) rather than dropped.
4. `HelperRequest` executes `helper/shortcuts.py current` with a 15-second watchdog (`SIGKILL` on timeout) and stamps the resulting snapshot with `(window, paneId, generation)` so stale responses are discarded.

### 2. Focused-window resolution & two-pass grounded lookup (`helper` → `extractor` → agent)

![Focused-Window Resolution & 2-Pass Grounded Lookup](diagrams/lookup-sequence.svg)

*Text alternative ([lookup-sequence.puml](diagrams/lookup-sequence.puml)):* On a debounced focus or Herdr event, `ShortcutService` runs `helper/shortcuts.py current`. The helper queries `hyprctl activewindow -j`, walks `/proc` and Herdr/tmux pane state to build `app_chain` (innermost app first), and fetches Hyprland bindings from `omarchy menu keybindings --print`. For each layer, `read_entry` checks user overrides, legacy `funcoder-app-shortcuts` user overrides, bundled `library/`, and cached lookups. `helper/shortcuts.py current` never spawns background lookups automatically: unknown apps remain `status: "missing"` until the user triggers `interactive-update` (**Update App Keys**), `interactive-customize` (**Customize with Agent**), or a right-click `relookup` on a non-`bundled`, non-`user` app tab. When `helper/shortcuts.py lookup <key>` runs (guarded by an `flock` lock so `current` reports `status: "pending"`), `helper/shortcut_extractor.py` collects local evidence; Pass 1 invokes the resolved system agent with tools disabled to organize that untrusted local text; if Pass 1 returns empty sections and `kind != "shell"`, Pass 2 invokes the agent with identity only (no local text, no unrestricted yolo flags) using read-only/web-only tools. The result is atomically written to cache and picked up by `ShortcutService`'s 2-second `pollTimer`.

### 3. Rendering, search, and held-key highlighting (`panel-ui` + `panel-logic`)

1. `CheatSheet.qml` receives `ShortcutService.snapshot`, resolves the active tab via `TabMemory.resolveTabIndex` (honoring `keepSelectedTab` first, then `(window, paneId)` memory, then default tab), and transforms raw sections through `ShortcutTransforms.js` and `DisplayLabels.js`.
2. Vertical rails (`left`/`right`) list sections top-to-bottom; horizontal strips (`top`/`bottom`) paginate columns left-to-right via `ColumnPages.js` and `ViewportPaging.js`.
3. Opening search (`toggleSearch`) sets `Panel.qml`'s `keyboardFocusMode` to `"exclusive"` (otherwise `"none"` so the focused app keeps keyboard input). `Search.js` merges `ui/SearchWords.json` with optional git-ignored `<plugin>/SearchWords.local.json`, classifies key words vs. text words, and returns sections ordered by tab order first, then best match tier and sheet order within each tab.
4. While the panel is open and highlighting is enabled, `HeldKeys.qml` polls `HeldKeys.lua` inside Hyprland and maps pressed XKB keycodes to keycap highlights in `KeyCombo.qml`.

## State and preference storage

| Path | Owner | Purpose |
| --- | --- | --- |
| `<plugin>/library/<key>.json` | `helper` (read-only), `extractor` (validated in CI) | Bundled, verified shortcuts for Omarchy's default GUI, TUI, and web apps. Wins over cached lookups and is never overwritten by agent lookups. |
| `$XDG_DATA_HOME/omarchy-cheatsheet/shortcuts/<key>.json` (default `~/.local/share/omarchy-cheatsheet/shortcuts/`) | `helper` (read/write, atomic rename) | Cached agent/native lookup results, plus user-authored overrides (`"source": "user"`). |
| `$XDG_DATA_HOME/funcoder-app-shortcuts/shortcuts/<key>.json` | `helper` (read-only fallback) | Legacy user-override fallback: read automatically when `"source": "user"` and no user override exists in `omarchy-cheatsheet/shortcuts/`. |
| `$XDG_DATA_HOME/omarchy-cheatsheet/apps.json` | `helper` | Discovered app inventory (`.desktop` entries and previously focused windows). |
| `$XDG_DATA_HOME/omarchy-cheatsheet/config.json` | `helper` | Optional overrides: `agent` (default `"auto"`), `agentPath`, `model`, `concurrency`, `timeoutSeconds`, `retryFailedHours`, `ignore`. |
| `$XDG_DATA_HOME/omarchy-cheatsheet/locks/` & `lookup.log` | `helper` | Per-app `flock` files (`lookup-<key>`) preventing duplicate lookups and reporting `pending` status; failure log. |
| `$XDG_STATE_HOME/omarchy/cheatsheet-prefs.json` (default `~/.local/state/omarchy/cheatsheet-prefs.json`) | `panel-ui` (`Panel.qml` via `lib/WindowChrome.js`) | Persisted UI preferences: `keepSelectedTab` (`true`), `hideXf86Keys` (`false`), `transparent` (`false`), `keyHoverTooltips` (`false`), `edge` (`"bottom"`), `monitor` (pinned monitor name, default `""`), `followFocusedMonitor` (`false`), `railWidth` (L/R override in px, `null` when automatic), and `horizontalHeight` (T/B override in px, `null` when automatic). |
| In-memory (`lib/TabMemory.js`) | `panel-logic` | Per-`(window, paneId)` remembered tab selections for the lifetime of the shell session. |
| `<plugin>/ui/SearchWords.json` & optional `<plugin>/SearchWords.local.json` | `panel-ui` / `panel-logic` | Shipped and user-local search synonyms merged by `Search.mergeWords`. |

## External interfaces

- **Omarchy Shell / Quickshell (`Panel.qml`):** Loaded as panel plugin `ntw.cheatsheet`. Exposes IPC methods (`open`, `close`, `toggle`, `dismiss`, `switchTab`, `previousTab`, `pageUp`, `pageDown`, `cycleEdge`, `cycleMonitor`, `toggleFollowFocusedMonitor`, `widen`, `narrow`, `resetSize`, `adjustSize`, `adjustWidth`, `toggleAllChords`, `toggleGrouping`, `toggleKeyHighlights`, `togglePagingHints`, `toggleHelp`, `toggleKeyReference`, `toggleKeepTab`, `toggleTransparency`, `toggleHideXf86`, `toggleKeyHoverTooltips`, `updateAppKeys`, `customizeWithAgent`, `openManual`, `configure`, `toggleSearch`, `closeSearch`, `status`). Desktop bindings are read via `omarchy menu keybindings --print`.
- **Hyprland (`Panel.qml`, `HeldKeys.qml`, `HeldKeys.lua`, `helper/shortcuts.py`):** Layer-shell exclusive zone for tiling around the panel; `hyprctl` queries for `activewindow -j`, `general:gaps_out`, and `general:border_size`; Lua hook (`HeldKeys.lua`) for held keycode polling (Hyprland 0.56+).
- **Herdr (`service/ShortcutService.qml`, `helper/shortcuts.py`, `scripts/cheatsheet-herdr`):** Optional Unix socket (`$HERDR_SOCKET_PATH` or `$XDG_CONFIG_HOME/herdr/herdr.sock`) for live pane focus events and per-window/session pane resolution. Missing socket degrades cleanly without blocking the panel. See [Seeing the wrong app from herdr?](herdr-pane.md).
- **Omarchy default agent (`helper/agent_lookup.py`):** Resolves the headless CLI via `omarchy-default-agent` (or `$XDG_CONFIG_HOME/omarchy/defaults/agent`) and honors `omarchy-agent-account-home` / `OMARCHY_AGENT_<NAME>_HOME`. Supports 11 CLIs (`claude`, `codex`, `grok`, `agy`, `opencode`, `pi`, `omp`, `copilot`, `cursor-agent`, `qwen`, `kimi`).
- **Shortcut library & validator (`library/`, `scripts/check-shortcuts.py`):** Bundled JSON files are validated for schema, formatting, and forbidden/duplicate chords by `python3 scripts/check-shortcuts.py library` during `./verify.sh` / `just test`.

## Architecture decisions

- [0001: Bundle the shortcut helper and verified library inside the plugin](decisions/0001-self-contained-helper-and-library.md)
- [0002: Follow omarchy-default-agent with a two-pass grounded lookup](decisions/0002-omarchy-default-agent-and-grounded-lookup.md)
- [0003: Persist orientation-aware sizing, sticky tab selection, and tab-ordered search](decisions/0003-orientation-aware-sizing-and-sticky-tabs.md)
