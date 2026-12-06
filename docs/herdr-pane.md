---
kind: guide
status: active
last_verified: 2026-12-05
---

# Seeing the wrong Herdr pane?

The sheet can show another pane's shortcuts when two terminal clients share a Herdr server. Open a **new local Herdr window** with the launcher below. You can keep the old window open.

The “Seeing the wrong pane?” link means the sheet used the server’s focused pane and detected at least two terminal clients connected to that server. Two terminals can show different panes at the same time. Collie uses the API socket, so its connection does not count toward this link.

`ntw.cheatsheet` bundles `shortcuts.py` with stock Herdr support built in, so no separate helper patch is needed. This guide covers the optional per-window launcher.

## Open a window with per-window shortcuts

These commands assume Linux, stock Herdr 0.9.5, and foot. Run them from a regular terminal outside Herdr.

```sh
plugin="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/plugins/ntw.cheatsheet"
"$plugin/install.sh" --install-herdr-launcher
foot -e "$HOME/.local/bin/cheatsheet-herdr"
```

In the new window, select a pane and open the cheat sheet with your usual shortcut. To check that it follows this window, leave another window on a pane running a different app. The new window should show its own app's shortcuts, and the help link should disappear.

## Use it for future windows

In the desktop command or binding that starts your Herdr terminal, replace the executable after `foot -e`. For example, use `foot -e /home/YOUR-USER/.local/bin/cheatsheet-herdr` in place of `foot -e herdr`. Substitute your actual home path. Keep the cheat-sheet shortcut as it is.

The launcher runs your installed Herdr and tracks the pane that its local client receives from the server. Use it without arguments for a local window. If this is the first window after the server stopped, Herdr starts normally. Open a second window with the launcher to enable per-window selection. Explicit session arguments, remote launches, and custom socket paths use the normal lookup.

To undo the setup, restore `foot -e herdr` in the launch command. Then run this command to remove the optional launcher link.

```sh
plugin="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/plugins/ntw.cheatsheet"
"$plugin/install.sh" --remove-herdr-launcher
```
