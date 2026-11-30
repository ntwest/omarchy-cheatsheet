---
kind: process
status: active
last_verified: 2026-11-29
---

# Omarchy cheat sheet agent instructions

<!-- >>> repo-setup:repo-facts sha256:d7fb87c8dd88874bcd1dd57779cefa982982ef12aa8494ddcd61703f6be20405 -->
## Repository

The Omarchy shell loads the Qt Quick panel from `Panel.qml`. `SidePanelPage.qml` embeds the same cheat sheet in a side-panel host. `service/` gets shortcut data from the installed `funcoder.app-shortcuts` helper. `HeldKeys.lua` runs in Hyprland when key highlighting is enabled.

`./install.sh` links the checkout into the Omarchy plugin directory. The integration branch is `master`.
<!-- <<< repo-setup:repo-facts -->

<!-- >>> repo-setup:commands-and-gates sha256:032d366b56e84724184d6d262518e079c13f1e74caf3f6ad8248e7cd93dea4ce -->
## Checks and installation

- `just ci` or `just check` runs the full local gate.
- `just test` or `./verify.sh` runs Node, offscreen Qt, and installer checks.
- `just test-desktop` adds Quickshell integration checks in a desktop session.
- `./install.sh` installs the plugin. `./install.sh --check` checks the installed link.
- `just clean` removes this project's unlocked scratch runs. The ignored `.env.just` can set `BUILD_SCRATCH_ROOT`.
<!-- <<< repo-setup:commands-and-gates -->

<!-- >>> repo-setup:writing-and-review sha256:25f997b0a2b0d8200f7d73d6dd5dd2ca93f1300e73723d34c2d4a469f3e231d4 -->
## Writing and review

Use the writing-docs skills for documentation and the applicable adversarial-review policy for reviews. Follow [Agent Practice Docs](AGENT-PRACTICE-DOCS.md) for documentation metadata and checks.
<!-- <<< repo-setup:writing-and-review -->
