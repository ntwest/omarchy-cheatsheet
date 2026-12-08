---
kind: guide
status: active
last_verified: 2026-12-07
---

# Publishing to the Omarchy Plugin Marketplace

## Overview

The official Omarchy plugin marketplace lives in `omacom/omarchy-plugin-marketplace` (`https://plugins.omarchy.org`). New plugins are submitted via a GitHub Issue on that repository (not a pull request). Automated workflows validate the repository, manifest, Qt 6.12 QML compatibility, and a static security baseline on the exact `HEAD` commit SHA before a maintainer applies `approved-and-verified`.

## Security and privilege boundary

`ntw.cheatsheet` runs entirely unprivileged:

- No runtime path in `helper/shortcuts.py`, `helper/agent_lookup.py`, `helper/shortcut_extractor.py`, `Panel.qml`, `ui/CheatSheet.qml`, `ui/ConfigureMenu.qml`, `ui/HeldKeys.qml`, `ui/HeldKeys.lua`, or `service/ShortcutService.qml` invokes `pkexec`, `sudo`, `doas`, `ssh`, `git`, or Polkit D-Bus APIs.
- In `scripts/cheatsheet-setup.py`, the explicit opt-in `patched-herdr` subcommand invokes `git` to clone or pull `ntwest/ntw-omarchy-herdr-patches` and runs its local builder script. None of the setup subcommands invoke `pkexec`, `sudo`, `doas`, `ssh`, or Polkit D-Bus APIs.
- Local Polkit or SSH askpass customizations do not affect plugin execution, and `omarchy-plugin-add` disables interactive Git/SSH prompts (`GIT_TERMINAL_PROMPT=0`, `GIT_SSH_COMMAND="ssh -oBatchMode=yes"`).
- Note on the automated security baseline: `install.sh`, `./setup`, and `scripts/cheatsheet-setup.py` match the marketplace's `installer` filename heuristic and produce a non-blocking `review-required` outcome. Explain in **Maintainer notes** that these scripts are optional (local dev symlink, optional app-launcher entry, and opt-in hotkey/Herdr setup helper) and that standard `omarchy plugin add <repo> --enable` works without running any of them.

## Pre-submission checklist

1. **Manifest & repository checks**:
   - Single root `manifest.json` with `schemaVersion: 1`, `id: "ntw.cheatsheet"`, `author`, `description`, `kinds: ["panel"]`, `entryPoints.panel: "Panel.qml"`.
   - Zero symlinks anywhere in the repository (`omarchy-plugin-validate .` exits `0`).
   - All QML `Color.*` references qualified via `import qs.Commons as Commons` (`qt612-unqualified-color` clean).
2. **Required root documentation (`README.md` + `LICENSE`)**:
   - Root `LICENSE` (MIT) and `THIRD_PARTY_NOTICES.md` present.
   - `README.md` includes **Install**, **Update**, **Removal** (`omarchy plugin remove ntw.cheatsheet` plus optional bindings/state/data cleanup), and a concise **Dependencies** summary (`omarchy-shell`/Quickshell, `python3`, `hyprctl`/Hyprland 0.56+, optional `herdr`, optional `omarchy-default-agent`).
3. **Optional preview image**:
   - Commit a root `preview.png` (or `.webp`/`.jpg`/`.avif`, `<= 50 MB`, `<= 40 MP`) so the marketplace card shows a screenshot instead of the fallback graphic.
4. **Fresh-environment verification**:
   - Test with an empty `$XDG_DATA_HOME` (no legacy `funcoder-app-shortcuts` overrides shadowing `library/`).
   - Test with stock `herdr` (without custom client-origin builds or `herdr-desktop-pane`).
   - Test with `omarchy-default-agent` unset, and with stock Omarchy 4.6 `/usr/share/omarchy/default/hypr/bindings/` (no personal `bindings.lua` overrides).
   - Run `just ci` and `just test-desktop` inside `gui-sandbox` (followed by `gui-sandbox down`).
5. **Make repository public and submit**:
   - Change `https://github.com/ntwest/omarchy-cheatsheet` visibility from private to public.
   - Optionally pre-check at `https://plugins.omarchy.org/publish.html`.
   - Open a **Submit a plugin** issue on `omacom/omarchy-plugin-marketplace` (`[Plugin]: Cheat sheet`, Category `Desktop` or `System`, Tags `hyprland, quickshell, system`, with all 5 checklist items checked and the `Maintainer notes` explaining `install.sh`, `./setup`, and `scripts/cheatsheet-setup.py`).
   - Wait for the bot's validation + security-baseline comments and maintainer `approved-and-verified` label.

## Updating after publication

Scheduled catalog refreshes check compatibility only; published listings stay pinned to the verified commit until promoted via the **Verify and publish a newer upstream commit** (`verify-plugin.yml`) issue template on `omacom/omarchy-plugin-marketplace`.
