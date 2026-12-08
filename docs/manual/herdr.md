---
kind: reference
status: active
last_verified: 2026-12-08
---

# Custom Herdr & Keyboard Control

> Web version: [https://ntwest.github.io/omarchy-cheatsheet/herdr.html](https://ntwest.github.io/omarchy-cheatsheet/herdr.html)

This setup gives [Herdr `v0.9.5`](https://github.com/herdrdev/herdr/releases/tag/v0.9.5) on Omarchy a configuration-first `⌃` `Space` and `⌃` `⌥` keybinding profile, one small last-tab helper, and five optional patches.

> [!CAUTION]
> **Important: Do Not Report Patched-Build Issues to the Herdr Developers**
>
> If you install these patches, **DO NOT** report issues to the upstream Herdr developers. Reproduce the problem on full, unpatched stock Herdr `v0.9.5` before opening an upstream issue or contacting them. Report patched-build issues on [ntwest/ntw-omarchy-herdr-patches](https://github.com/ntwest/ntw-omarchy-herdr-patches/issues) instead.

## Why Custom Herdr & What It Changes

Stock [Herdr `v0.9.5`](https://github.com/herdrdev/herdr/releases/tag/v0.9.5) already works out of the box with Keyboard Cheatsheet in a single window. After you free `⌃` `⌥` from Hyprland using [Even Better Omarchy Keyboard](keyboard.md), this setup adds two pieces for keyboard-driven workflows with many workspaces or multiple Herdr windows.

- **Keyboard-first `config.toml` profile:** Puts panes, tabs, and workspaces on direct `⌃` `⌥` chords paired with a tmux-style `⌃` `Space` prefix. That leaves `⌃`, `⌥`, and bare keys free for Neovim, shell readline, and coding agents.
- **Five small patches for Herdr `v0.9.5` and one last-tab helper:** Adds `Home`/`End`/`PgUp`/`PgDn` key parsing, keeps keyboard-moved workspaces visible in the sidebar, and adds repeatable `[[keys.workspace_jump]]` bindings for multi-step jumps and workspace reordering (defaulting to 5-step on `Home`/`End` and 1-step reorder on `⇧` `Pg↑`/`Pg↓`). The `herdr-last-tab` helper adds jump-to-last-tab, while native per-client pane lookup gives multi-window Keyboard Cheatsheet tracking without a wrapper.

**Stock Herdr `v0.9.5` + `config.toml`**

Needs no compilation and works out of the box with Keyboard Cheatsheet in single-window setups. Covers pane split, focus, swap, zoom, close, and resize-mode chords, plus tab create, switch, cycle, rename, close, and reorder chords. Also includes workspace create, rename, close, prefix cycling, and `herdr-last-tab` on `⌃` `⌥` `0`.

**Patched Herdr `v0.9.5` (5 Patches)**

Adds `Home`/`End`/`PgUp`/`PgDn` key parsing, sidebar auto-scroll when moving workspaces, repeatable `[[keys.workspace_jump]]` jump and reorder rules with any step size (default 5), and native per-client selected-pane lookup for multi-window Keyboard Cheatsheet tracking.

## Install & Remove From Cheatsheet Configuration

You can build, configure, or undo Custom Herdr from [Cheatsheet Configuration](configure.md) without running shell commands by hand. Open it with `❖` `Space` → **Cheatsheet Configuration** or `❖` `⌃` `⌥` `⇧` `K`, then follow these steps.

1. Run **Apply Layered Chord Rebinds** from [Even Better Omarchy Keyboard](keyboard.md) so Hyprland frees `⌃` `⌥` for Herdr.
2. Run **Build & Install Patched Herdr (v0.9.5)**. The builder checks out Herdr `v0.9.5`, applies the five patches, and builds `~/.local/bin/herdr` without root while leaving stock `/usr/bin/herdr` untouched. It installs the `herdr-last-tab` helper and the matching `tui_herdr.json` cheat-sheet override, and merges the keybindings into `~/.config/herdr/config.toml` while keeping your `[theme]`, `[font]`, `[agents]`, and unrelated keys. If Rust and `cargo` are missing, it offers to run `omarchy-install-dev-env rust` and waits for the install to finish before compiling.
3. Close all open Herdr windows, run `herdr server stop`, and reopen Herdr so both the client and server run the new build.

![Build and Install Patched Herdr (v0.9.5) row in Cheatsheet Configuration](../../site/assets/cfg-07-patched-herdr-build.png)

***One-step build & configure:** builds Herdr `v0.9.5` into `~/.local/bin/herdr`, installs helpers, safely merges `config.toml`, and syncs the cheat sheet.*

Run **Remove Patched Herdr & Config** in Cheatsheet Configuration to revert cleanly at any time. It removes only the patched binary, helpers, managed config blocks, cheat-sheet override, and build cache. It restores any shadowed keys and leaves stock `/usr/bin/herdr` active again.

![Remove Patched Herdr and Config row in Cheatsheet Configuration](../../site/assets/cfg-08-patched-herdr-remove.png)

***Clean uninstall:** removes the patched build and managed blocks while keeping your existing `config.toml` settings intact.*

> [!TIP]
> **`cheatsheet-herdr` Is Not Needed With Patches 0004 + 0005**
>
> Patches 0004 and 0005 add native per-client pane lookup directly to Herdr, so you do **not** need to enable **Enable Multi-Window Herdr Tracking** in [Cheatsheet Configuration](configure.md).

## Declarative `config.toml` Keybinding Profile

The complete `[keys]` profile lives in [`ntw-omarchy-herdr-patches/config/config.toml`](https://github.com/ntwest/ntw-omarchy-herdr-patches/blob/master/config/config.toml). Every common action has a fast direct `⌃` `⌥` chord paired with a tmux-style `⌃` `Space` prefix sequence.

### Panes & General

| Action | Direct Chord | Prefix Sequence | `config.toml` Key |
| --- | --- | --- | --- |
| Reload config / Help / Detach / Copy mode | — | `⌃` `Space` `q` / `?` / `d` / `[` | `reload_config`, `help`, `detach`, `copy_mode` |
| Split vertical (side-by-side) | `⌃` `⌥` `⏎` | `⌃` `Space` `v` | `split_vertical` |
| Split horizontal (stacked) | `⌃` `⌥` `⇧` `⏎` | `⌃` `Space` `h` | `split_horizontal` |
| Close pane | `⌃` `⌥` `X` | `⌃` `Space` `x` | `close_pane` |
| Toggle pane zoom | `⌃` `⌥` `Z` | `⌃` `Space` `z` | `zoom` |
| Toggle last pane | `⌃` `⌥` `;` | `⌃` `Space` `;` | `last_pane` |
| Focus pane | `⌃` `⌥` `←` `→` `↑` `↓` | — | `focus_pane_left` / `down` / `up` / `right` |
| Swap pane | `⌃` `⌥` `⇧` `←` `→` `↑` `↓` | — | `swap_pane_left` / `down` / `up` / `right` |
| Enter pane resize mode | — | `⌃` `Space` `⌃` `←` `→` `↑` `↓` | `resize_mode` |
| Rename pane | — | `⌃` `Space` `⇧` `O` | `rename_pane` |

### Tabs

| Action | Direct Chord | Prefix Sequence | `config.toml` Key |
| --- | --- | --- | --- |
| New tab | `⌃` `⌥` `T` | `⌃` `Space` `c` | `new_tab` |
| Rename tab | `⌃` `⌥` `R` | `⌃` `Space` `r` | `rename_tab` |
| Close tab | `⌃` `⌥` `W` | `⌃` `Space` `k` | `close_tab` |
| Switch to tab 1–9 | `⌃` `⌥` `1`–`9` | `⌃` `Space` `1`–`9` | `switch_tab` |
| Previous / next tab | `⌃` `⌥` `⇧` `⇥` / `⌃` `⌥` `⇥` | `⌃` `Space` `p` / `n` | `previous_tab`, `next_tab` |
| Move tab left / right | `⌃` `⌥` `[` / `]` | — | `move_tab_previous`, `move_tab_next` |

### Workspaces

| Action | Direct Chord | Prefix Sequence | `config.toml` Key |
| --- | --- | --- | --- |
| New workspace | `⌃` `⌥` `N` | `⌃` `Space` `⇧` `C` | `new_workspace` |
| Rename workspace | `⌃` `⌥` `⇧` `R` | `⌃` `Space` `⇧` `R` | `rename_workspace` |
| Close workspace | `⌃` `⌥` `⇧` `W` | `⌃` `Space` `⇧` `K` | `close_workspace` |
| Previous / next workspace | `⌃` `⌥` `Pg↑` / `Pg↓`1 | `⌃` `Space` `⇧` `P` / `⇧` `N` | `previous_workspace`, `next_workspace` |

### Patched & Helper Actions

| Action | Direct Chord | Requires | `config.toml` Key / Command |
| --- | --- | --- | --- |
| Jump to last tab | `⌃` `⌥` `0` | Helper (works on stock `v0.9.5`) | `herdr-last-tab` |
| Move workspace up / down 1 slot | `⌃` `⌥` `⇧` `Pg↑` / `Pg↓` | 0001 0002 0003 | `[[keys.workspace_jump]]` (`step = 1`, `mode = "move"`) |
| Jump up / down 5 workspaces | `⌃` `⌥` `Home` / `End` | 0001 0003 | `[[keys.workspace_jump]]` (`step = 5`, `mode = "focus"`) |
| Move workspace up / down 5 slots | `⌃` `⌥` `⇧` `Home` / `End` | 0001 0002 0003 | `[[keys.workspace_jump]]` (`step = 5`, `mode = "move"`) |

1 On stock Herdr `v0.9.5` without Patch 0001, omit `ctrl+alt+pageup`/`pagedown` and the `[[keys.workspace_jump]]` blocks. Keep `⌃` `Space` `⇧` `P` / `⇧` `N` for workspace cycling. With Patch 0003, you can add as many `[[keys.workspace_jump]]` entries as you like with different keys and step sizes.

> [!WARNING]
> **Unbinding Stock `resize_pane_*` on Herdr `v0.9.5`**
>
> ```bash
> resize_pane_left = ""
> resize_pane_down = ""
> resize_pane_up = ""
> resize_pane_right = ""
> ```

**Build & Install Patched Herdr (v0.9.5)** merges this profile into `~/.config/herdr/config.toml` without overwriting unrelated settings. It creates a timestamped backup and validates the TOML before writing. Press `⌃` `Space` `q` inside Herdr anytime to reload.

## Included Patches & Socket Helpers

[`ntw-omarchy-herdr-patches/patches`](https://github.com/ntwest/ntw-omarchy-herdr-patches/tree/master/patches) keeps five small `git format-patch` commits against upstream Herdr `v0.9.5` instead of a full fork. One small socket helper in [`bin/`](https://github.com/ntwest/ntw-omarchy-herdr-patches/tree/master/bin) pairs with them: `herdr-last-tab` for `⌃` `⌥` `0`.

| Patch | Summary | What It Enables |
| --- | --- | --- |
| 0001 | **Home & Page keys in keybindings** | Adds `home`, `end`, `pageup`, and `pagedown` parsing so workspace cycling and jumps can live on `⌃` `⌥` `Pg↑` / `Pg↓` / `Home` / `End`. |
| 0002 | **Keep moved workspace visible in sidebar** | Scrolls the sidebar to reveal the focused workspace after `workspace.move` so keyboard reordering never loses sight of the active row. |
| 0003 | **Configurable `[[keys.workspace_jump]]` bindings** | Adds repeatable `[[keys.workspace_jump]]` rules (`key`, `direction`, `step` defaulting to 5, and `mode = "focus"\|"move"`) so you can bind multiple jump and reorder distances in `config.toml`. |
| 0004 | **Client selected-pane lookup API** | Exposes per-client selected pane lookup over the Herdr socket API for multi-window setups. |
| 0005 | **Guard pane input with client selection** | Guards pane input using per-client selection so multiple Herdr windows sharing one server never misroute input. |

> [!NOTE]
> **Why These Five Could Not Be Shell Helpers**
>
> Shell helpers using `[[keys.command]]` only cover actions Herdr's socket API already exposes, such as `tab.focus`. The five patches touch internal Herdr state that external scripts cannot reach: 0001 teaches Herdr's key parser new key names, 0002 scrolls the UI sidebar after a move, 0003 runs configurable multi-step jumps and worktree-safe reorders natively in Rust without shelling out, and 0004/0005 track per-client pane selection in the server/client protocol.

## Manual CLI & Build Commands

**Cheatsheet Configuration** automates every step above. Expand a section below to run CLI commands by hand, apply only the stock Herdr config profile, or build in your own checkout.

```bash
# Full build & install (Herdr v0.9.5 -> ~/.local/bin/herdr + helpers + config + override):
python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py patched-herdr --install

# Preview without changing files:
python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py patched-herdr --install --dry-run

# Clean uninstall (restores stock /usr/bin/herdr & shadowed config keys):
python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/cheatsheet-setup.py patched-herdr --remove
```

```bash
git clone https://github.com/ntwest/ntw-omarchy-herdr-patches.git

# Full build + helpers + config + cheat-sheet override:
./ntw-omarchy-herdr-patches/install.sh --build

# Stock Herdr v0.9.5 only (no build; safe config merge + last-tab helper):
./ntw-omarchy-herdr-patches/install.sh --config --stock --helpers

# Undo config merge only (or full --uninstall):
./ntw-omarchy-herdr-patches/install.sh --remove-config
./ntw-omarchy-herdr-patches/install.sh --uninstall
```

Prerequisites: `git`, Rust/`cargo`, and `jq`.

```bash
git clone --branch v0.9.5 https://github.com/herdrdev/herdr.git
cd herdr
git am --3way ../ntw-omarchy-herdr-patches/patches/*.patch
cargo build --release
install -Dm755 target/release/herdr ~/.local/bin/herdr
which herdr && herdr --version
```

```bash
./ntw-omarchy-herdr-patches/install.sh --helpers --config --cheatsheet
python3 ~/.config/omarchy/plugins/ntw.cheatsheet/scripts/check-shortcuts.py ~/.local/share/omarchy-cheatsheet/shortcuts/tui_herdr.json
```
