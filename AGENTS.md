---
kind: process
status: active
last_verified: 2026-12-05
---

# Omarchy cheat sheet agent instructions

<!-- >>> repo-setup:repo-facts sha256:d0edb04ec64b4555cee7ba3f603c9afaf3e192386506432b0d1e9ad08fb8cd6d -->
## Repository

The Omarchy shell loads the Qt Quick panel from `Panel.qml`. `service/` gets shortcut data from the bundled `helper/shortcuts.py` helper (using `helper/shortcut_extractor.py`, `helper/agent_lookup.py`, `library/`, and `omarchy-default-agent`). `ui/HeldKeys.lua` runs in Hyprland when key highlighting is enabled.

`./install.sh` copies the runtime files into the Omarchy plugin directory. The integration branch is `master`.
<!-- <<< repo-setup:repo-facts -->

<!-- >>> repo-setup:commands-and-gates sha256:032d366b56e84724184d6d262518e079c13f1e74caf3f6ad8248e7cd93dea4ce -->
## Checks and installation

- `just ci` or `just check` runs the full local gate.
- `just test` or `./verify.sh` runs Node, Python unit tests, `library/` shortcut validation, offscreen Qt, and installer checks.
- `just test-desktop` adds Quickshell integration checks in a desktop session.
- `./install.sh` installs the plugin. `./install.sh --check` verifies the installed copy.
- `just clean` removes this project's unlocked scratch runs. The ignored `.env.just` can set `BUILD_SCRATCH_ROOT`.
<!-- <<< repo-setup:commands-and-gates -->

<!-- >>> repo-setup:writing-and-review sha256:25f997b0a2b0d8200f7d73d6dd5dd2ca93f1300e73723d34c2d4a469f3e231d4 -->
## Writing and review

Use the writing-docs skills for documentation and the applicable adversarial-review policy for reviews. Follow [Agent Practice Docs](AGENT-PRACTICE-DOCS.md) for documentation metadata and checks.
<!-- <<< repo-setup:writing-and-review -->
