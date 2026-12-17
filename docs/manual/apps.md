---
kind: reference
status: active
last_verified: 2026-12-15
---

# App Shortcuts & Updates

> Web version: [https://ntwest.github.io/omarchy-cheatsheet/apps.html](https://ntwest.github.io/omarchy-cheatsheet/apps.html)

The panel detects nested apps and web apps automatically, protects your personal overrides across updates, and refreshes app shortcuts on demand.

## Nested Layer Detection

The panel inspects the focused Wayland window and builds an ordered list of tabs. It puts the innermost program first, then any multiplexer or terminal host, and finally the global **Desktop**, **Window**, **Apps**, and **System** tabs.

- **Desktop apps:** Matches the window class against 85 bundled shortcut files in `library/`.
- **Web apps:** Detects Omarchy web apps such as `omarchy.org`, ChatGPT, Discord, and YouTube by hostname and loads site-specific shortcuts.
- **Terminals & multiplexers:** Walks into Foot, Ghostty, Alacritty, Kitty, Herdr, and tmux to show tabs for both the foreground TUI, such as Neovim, Lazygit, Yazi, or a coding agent, and the multiplexer around it.

## Updating App Keys & Customizing with Your AI Agent

Press `❖` `⌃` `⌥` `U`, click **Customize with Agent** in the Cheatsheet Guide, or right-click any app tab.

- **Missing or empty app tab:** Launches `omarchy-agent-prompt` with your configured Omarchy default agent, the target JSON path, and pre-loaded local shortcut evidence extracted from the installed app (Qt/QML files, GTK `.ui` files, config files, man pages, and `--help` output) so you can review and save verified shortcuts interactively.
- **Existing app or global tab:** Opens `omarchy-agent-prompt` with the bundled `skills/customizing-cheatsheet/SKILL.md` skill and your active tab context. Your agent asks what to change, such as reordering sections, hiding unused shortcuts, adding custom bindings, or tuning preferences and hotkeys, without touching `library/`.

Updates run only when you ask for them. The panel never starts background agent lookups when you switch windows.

## Personal Overrides

Your customized shortcut files live in `~/.local/share/omarchy-cheatsheet/shortcuts/<key>.json` with `"source": "user"`. Because they sit outside the plugin's bundled `library/` directory, plugin updates never overwrite your personal bindings.

Run **Check Bindings & Run Doctor** in [Cheatsheet Configuration](configure.md) anytime to validate your personal override files against the shortcut schema.

## Using an Existing Agent Session

To use an existing Claude, Codex, Grok, or other agent session instead, copy the prompt below and fill in what you want changed.

```bash
Read ~/.config/omarchy/plugins/ntw.cheatsheet/skills/customizing-cheatsheet/SKILL.md and help me customize my Omarchy cheat sheet.

Here is what I want to change:
- [e.g. In Brave, move Tabs to the top and hide Developer Tools]
- [e.g. In Neovim, add my custom leader shortcuts from ~/.config/nvim]
- [e.g. Hide XF86 media keys and use SUPER + ALT as my cheat sheet prefix]

Save all app changes as user overrides (never edit library/) and validate with check-shortcuts.py and doctor when done.
```
