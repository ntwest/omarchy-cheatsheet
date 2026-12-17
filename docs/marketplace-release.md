---
kind: guide
status: active
last_verified: 2026-12-16
---

# Omarchy Plugin Marketplace releases

## Current marketplace snapshot

The Omarchy Plugin Marketplace listed `ntw.cheatsheet` on December 9, 2026. Its registry records the listed commit from `master` and a maintainer-reviewed security baseline. Use the update form for the next release. [Listed commit](https://github.com/ntwest/omarchy-cheatsheet/commit/91ba21aac74457fae2344646e414c30fcd658c6f) · [Marketplace registry](https://github.com/omacom/omarchy-plugin-marketplace/blob/main/registry.json)

## Security boundary and optional setup

The panel and its shortcut helpers run as the current user. On Hyprland Lua sessions while `keepLoaded: true`, `ui/RuntimeBindings.qml` and `scripts/runtime_bindings.py` register non-conflicting default `SUPER + CTRL + ALT` bindings in memory via `hyprctl` (re-applied on `configreloaded` and removed on unload without editing `~/.config/hypr/`). The optional `patched-herdr` setup command uses Git to fetch the pinned Herdr patches and invokes their builder. The standard `omarchy plugin add <repo> --enable` flow loads the plugin without the development installer or optional setup commands.

The baseline for the listed commit reported `review-required` for the `installer` capability with zero findings. In the update's maintainer notes, explain that `install.sh` copies the plugin locally, `./setup` creates an app launcher entry, `scripts/runtime_bindings.py` registers only unclaimed default hotkeys in the active Hyprland Lua session (with unload cleanup and zero dotfile writes), and `scripts/cheatsheet-setup.py` provides opt-in persistent hotkey and Herdr setup. Review the bot's new report for the candidate commit.

## Checks before an update request

1. Check the root `manifest.json` and run `omarchy-plugin-validate .`. Keep the `ntw.cheatsheet` panel ID and `Panel.qml` entry point. Check QML compatibility with Qt 6.12, including qualified `Commons.Color` references.
2. Verify that the [README](../README.md) covers installation, requirements, updates, and removal. Keep the root [MIT license](../LICENSE), [third-party notices](../THIRD_PARTY_NOTICES.md), and [preview image](../preview.png) with the release.
3. Run `just ci`. Run `just test-desktop` in `gui-sandbox` and tear down the sandbox afterwards.
4. Smoke-test the candidate with stock Omarchy bindings, stock Herdr, no configured default agent, and empty XDG data. Also run `python3 -B scripts/cheatsheet-setup.py doctor` in a profile with existing legacy data to identify overrides that take precedence over bundled shortcuts.

## Submit an update request

1. Get the owner's approval before opening a public update request. Confirm that the approved candidate is the public repository's current HEAD and record its full 40-character SHA.
2. Open **Verify or update a listed plugin** and choose **Verify and publish a newer upstream commit**. Provide `ntw.cheatsheet`, the public repository URL, and that SHA. [Marketplace verification form](https://github.com/omacom/omarchy-plugin-marketplace/issues/new?template=verify-plugin.yml)
3. Check the bot's compatibility and security reports against the requested SHA. An authorized marketplace maintainer applies `approved-and-verified`. The marketplace replaces the listing snapshot after verification and publication succeed. [Marketplace verification guide](https://github.com/omacom/omarchy-plugin-marketplace/blob/main/VERIFICATION.md#promoting-a-plugin-update)
