---
name: resolving-apps-within-apps
description: >
  Use when the focused window is a terminal, herdr, tmux, or another multiplexer,
  a browser, or a web app, and a cheat sheet might show the host instead of the
  program or site inside it, or might add a tab from the window title, from
  another pane, or from the browser around a site.
---

<!-- agent-practice-docs: ignore -->

# Apps within apps

The sheet gets one tab per program that is actually in this window, innermost first, and a Desktop tab last. The window class is often the host. A tab you cannot prove is left off.

Writing the shortcut rows for one of those programs is `organizing-an-unknown-app`. Each tab lists only that layer's keys.

## The tab list

Proven layers, innermost first. Then Desktop, which is the Hyprland binds. Desktop is always last, including when it is the only other tab.

A terminal's foreground program is the inner app, except a shell prompt (`bash`, `zsh`, `fish`, `sh`, `dash`, `nu`, `elvish`, `xonsh`). At a prompt the terminal itself is the app. There is no shell tab.

When that foreground program is `herdr` or `tmux`, the program in the pane is a further inner tab. It is not a child of the terminal window. The multiplexer has to be asked:

- Herdr: prove the pane from this window's client pid and window address (`herdr-desktop-pane`), then `herdr pane process-info` for that pane. The server's globally focused pane can belong to another window, so it is not proof. The window title is not proof.
- tmux: `tmux display-message -p '#{pane_current_command}'`.

No answer means stop at the multiplexer. Do not add the editor the title names.

The terminal is the next tab after the programs inside it. Class `herdr-foot` labels that tab `Foot-herdr`. Class `herdr-kitty` labels it `Kitty-herdr`. Any other foot window stays Foot.

The walk stops after three terminal-program layers, then the terminal tab is added if it is not already there. A full stack is the inner program, the multiplexer, the terminal, and Desktop.

A standalone web-app class is the site alone. The class looks like `chrome-youtube.com__-Default` (also `chromium`, `brave`, `msedge`, `vivaldi`, `helium`, `opera`, then the host, then `__`). The tab is that site (`web:youtube.com`) and its keys are the site's keys. There is no browser tab beside it. A normal browser window, whose class is just the browser, is the browser. Do not split out whatever page it has open.

Several Omarchy shell plugins share the class `org.quickshell`. The app is the plugin the window title names, not Quickshell. One plugin tab, then Desktop.

## Examples

| Window | Tabs |
| --- | --- |
| `herdr-foot`, foreground `herdr`, pane not proven, title `notes.md — nvim` | Herdr, Foot-herdr, Desktop |
| That same window, pane proven to be `yazi` | Yazi, Herdr, Foot-herdr, Desktop |
| Foot sitting at a zsh prompt | Foot, Desktop |
| `chrome-youtube.com__-Default` | YouTube, Desktop |
| Class `Chromium`, a normal window | Chromium, Desktop |

## Excuses that add a tab you cannot prove

| Excuse | What is wrong |
| --- | --- |
| "The title says nvim, and nothing else can name the pane" | That is the case for leaving the inner tab off. The title is not a match. |
| "Herdr's focused pane is nvim" | That pane may be the other Herdr window. Use this window's proven pane only. |
| "YouTube still needs a Chromium tab for app-mode keys" | A web-app class is the site. The browser's keys are not this window's sheet. |

## Signs the tabs are the host, not the app

An editor tab taken from the window title. A tab taken from Herdr's globally focused pane. A browser tab next to a `web:` site. No Desktop tab. A bash or zsh tab at a prompt. A herdr-foot terminal labeled Foot.
