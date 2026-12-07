---
kind: decision
status: active
date: 2026-12-06
last_verified: 2026-12-06
---

# 0001: Bundle the shortcut helper and verified library inside the plugin

## Agent Index

- **Kind:** decision
- **Status:** active
- **Last verified:** 2026-12-06
- **Read when:** changing where `shortcuts.py` or `library/` lives, modifying shortcut lookup precedence, or revisiting the legacy `funcoder-app-shortcuts` fallback.
- **Search terms:** ADR 0001, self-contained plugin, vendored shortcuts.py, library, funcoder.app-shortcuts, legacy fallback, precedence.

## Context

Originally, `ntw.cheatsheet` depended at runtime on a separate Omarchy plugin (`funcoder.app-shortcuts`) to supply `shortcuts.py` and its shortcut database. That split created three recurring problems:

1. **Broken out-of-the-box install:** Installing `ntw.cheatsheet` via `omarchy plugin add` failed until the user also installed and kept `funcoder.app-shortcuts` in sync.
2. **Helper drift on nested layers:** Multi-layer terminal, multiplexer, and stock Herdr pane resolution required helper behavior that could not be guaranteed when the helper lived in another plugin repository, forcing local patches (`integration/funcoder-herdr.patch`).
3. **Unchecked LLM lookups for default Omarchy apps:** Relying on live lookups for stock GUI, TUI, and web apps added latency and risked hallucinated bindings for apps that ship with Omarchy.

At the same time, users upgrading from the earlier setup already had hand-edited shortcut overrides with `"source": "user"` in `~/.local/share/funcoder-app-shortcuts/shortcuts/`.

## Decision

Bundle `shortcuts.py`, `agent_lookup.py`, `shortcut_extractor.py`, and the verified `library/` directory directly inside `ntw.cheatsheet`, and drop the runtime dependency on `funcoder.app-shortcuts`.

`RuntimePaths.js` resolves the helper strictly inside this plugin (`~/.config/omarchy/plugins/ntw.cheatsheet/shortcuts.py`), and `install.sh` refuses to link a checkout if `shortcuts.py` or `library/` is missing.

`shortcuts.py` (`read_entry`) resolves shortcut entries in strict precedence order:

1. User override (`"source": "user"`) in `$XDG_DATA_HOME/omarchy-cheatsheet/shortcuts/<key>.json`
2. Legacy user override (`"source": "user"`) in `$XDG_DATA_HOME/funcoder-app-shortcuts/shortcuts/<key>.json`
3. Bundled verified entry in `library/<key>.json` (never overwritten by agent lookups)
4. Cached lookup result in `$XDG_DATA_HOME/omarchy-cheatsheet/shortcuts/<key>.json`

The bundled `library/` and attribution remain documented in [THIRD_PARTY_NOTICES.md](../../THIRD_PARTY_NOTICES.md) and validated in CI by `scripts/check-shortcuts.py library`.

## Consequences

- **Self-contained installation:** `omarchy plugin add https://github.com/ntwest/omarchy-cheatsheet.git --enable` works without installing a second plugin or applying helper patches.
- **Instant, verified coverage for stock apps:** Bundled `library/` entries load immediately without invoking an agent CLI, while user overrides still win cleanly.
- **Zero-migration upgrade path:** Existing `funcoder-app-shortcuts` user-marked overrides continue to work automatically until the user migrates or replaces them.
- **Maintenance ownership:** Upstream improvements from `funcoder/omarchy-app-shortcuts` must be pulled into this repository intentionally rather than arriving via another plugin's update.
- **Revisit condition:** Revisit only if Omarchy introduces a first-party, versioned system shortcut daemon with stable multi-layer and Herdr pane contracts.

## Supersedes / Superseded-by

- Supersedes: none (initial architecture record for the self-contained plugin boundary; related to [the architecture guide](../architecture.md)).
- Superseded-by: none.
