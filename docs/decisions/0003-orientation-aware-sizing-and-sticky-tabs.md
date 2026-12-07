---
kind: decision
status: active
date: 2026-12-06
last_verified: 2026-12-06
---

# 0003: Persist orientation-aware sizing, sticky tab selection, and tab-ordered search

## Agent Index

- **Kind:** decision
- **Status:** active
- **Last verified:** 2026-12-06
- **Read when:** modifying `Panel.qml` sizing/prefs persistence, `WindowChrome.js`, `TabMemory.js`, or search section ordering in `Search.js`.
- **Search terms:** ADR 0003, orientation-aware sizing, railWidth, horizontalHeight, cheatsheet-prefs.json, keepSelectedTab, sticky tabs, tab-ordered search.

## Context

The cheat sheet panel can dock along any of the four screen edges (`right`, `top`, `left`, `bottom`), switches between nested app layers and four global tabs (`Desktop`, `Window`, `Apps`, `System`), and supports live cross-tab search. Three UX issues emerged during real desktop use:

1. **Single size preference broke edge cycling:** A side rail (`left`/`right`) needs a narrow width (default 10% of screen width, clamped 210–420 px, widenable to 640 px or 45% of screen), whereas a horizontal strip (`top`/`bottom`) needs a compact height (default 25% of screen height, clamped 220–640 px or 50% of screen). Sharing one size value or resetting size on edge change forced users to resize every time they cycled edges.
2. **Focus changes disrupted reading global tabs:** When a user intentionally inspected a global tab (such as `System` or `Window`) and switched focus between windows, resetting the tab back to the innermost app tab on every refresh was jarring. Conversely, some users want per-window / per-Herdr-pane recall when returning to a window.
3. **Global score-only search ordering scrambled context:** Ordering search sections purely by best row score interleaved `System`, `Desktop`, and focused-app results unpredictably, making it harder to scan shortcuts for the active app first.

## Decision

Adopt three coordinated UI state rules across `Panel.qml`, `WindowChrome.js`, `TabMemory.js`, and `Search.js`:

1. **Separate orientation-aware size preferences:** Persist `railWidth` (for `left`/`right`) and `horizontalHeight` (for `top`/`bottom`) as independent fields alongside `keepSelectedTab` in `$XDG_STATE_HOME/omarchy/cheatsheet-prefs.json` (default `~/.local/state/omarchy/cheatsheet-prefs.json`). `widen` (`=`) and `narrow` (`-`) step the active axis by 40 px and save immediately; cycling edges preserves both saved dimensions.
2. **Sticky tab selection (`keepSelectedTab`, default `true`) with per-window/pane memory:** `TabMemory.resolveTabIndex` checks, in order:
   - If `keepSelectedTab` is enabled and `previousKey` still exists in the new tab list, keep it selected.
   - Otherwise, if `TabMemory` remembers a tab for `(window, paneId)` in this shell session, recall it.
   - Otherwise, fall back to the default index (the innermost app tab, or `Desktop`).
   Users can toggle `keepSelectedTab` via `toggleKeepTab` IPC or `open({"keepSelectedTab": ...})`.
3. **Tab-ordered search results (`Search.js`):** `Search.search` orders matching sections by `tabIndex` first (matching the panel's tab order: focused app layers from innermost outward, then `Desktop`, `Window`, `Apps`, `System`), and then by best match tier and sheet position within each tab. Sections containing only tier-4 (section/search-word) matches are marked `related: true` and placed after stronger matches within their tab.

## Consequences

- **Predictable layout across edges:** Users can tune rail width and horizontal bar height once and cycle edges freely without losing either setting.
- **Stable reading experience:** Browsing a global tab survives window focus changes by default, while per-window and per-Herdr-pane tab recall still works when `keepSelectedTab` is disabled or when a previous app-specific tab disappears.
- **Predictable search scanning:** Focused-app matches always appear ahead of global desktop/system matches, even when a global binding happens to share the same match tier.
- **Accepted cost:** `cheatsheet-prefs.json` becomes a small persisted schema (`railWidth`, `horizontalHeight`, `keepSelectedTab`) that `WindowChrome.parsePrefs` / `serializePrefs` must keep backwards-compatible; session tab choices remain in-memory (`TabMemory.js`) and reset when the shell restarts.
- **Revisit condition:** Revisit if the panel adds per-monitor profiles or if users request global-score-first search ranking as a toggle.

## Supersedes / Superseded-by

- Supersedes: none (documents the stabilized sizing, tab-memory, and search-ordering behavior; related to [the architecture guide](../architecture.md)).
- Superseded-by: none.
