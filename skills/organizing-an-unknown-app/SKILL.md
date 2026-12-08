---
name: organizing-an-unknown-app
description: >
  Use when writing, correcting, or organizing a cheat-sheet shortcut file for an
  app with no trusted entry, when a lookup or a model invented keys, when the
  shortcut docs are only on the web, when an empty sheet is called a failure,
  or when asked how to organize an unknown, new, or unverified app (a generated
  tui file, source user, library, omarchy-cheatsheet).
---

<!-- agent-practice-docs: ignore -->

# Organize an unknown app

A row goes in the file only when a source you can name shows that key. No file is the finished result when you cannot name one. The sheet shows a saved file as that app's keys.

Which tabs a terminal, multiplexer, or web app gets is `resolving-apps-within-apps`.

## Where the file lives

User-checked shortcuts go in `~/.local/share/omarchy-cheatsheet/shortcuts/<file>.json`. Bundled shortcuts shipped with this plugin live in `library/<file>.json`. The app key keeps its colon: `app:tensaku`, `tui:yazi`, `web:youtube.com`. The filename replaces the colon, and any character outside `A-Za-z0-9._-`, with `_`. `app:tensaku` is `app_tensaku.json`.

```json
{
  "key": "tui:yazi",
  "name": "Yazi",
  "source": "user",
  "checked": "2026-11-27",
  "sections": [
    {
      "title": "Start here: folders",
      "shortcuts": [
        {"keys": "Left / Backspace", "action": "Parent folder"},
        {"keys": "g n", "action": "New folder; avoids Foot Ctrl+Shift+N"}
      ]
    }
  ]
}
```

Set `source` to `user` only after a person has checked the rows. When you do, set `checked` to a non-empty note of that check, such as the date. A checker reports `source: user` when `checked` is missing or blank. A normal lookup will not replace that file. The plugin `library/` directory (`"source": "bundled"`) is the other copy that wins over a lookup. Do not invent a source such as `not-verified`.

## Extract local evidence first

Run the deterministic extractor BEFORE doing any web lookup or manual guessing:

```bash
python3 helper/shortcut_extractor.py <target> --json
```

`helper/shortcut_extractor.py` deterministically harvests local evidence from installed binaries, packages, and configs: QML `Shortcut`/`Keys` definitions, GTK `.ui`/`.gresource` accelerators, KXMLGUI `.rc` files, user and system config files, `/usr/share/doc`, man pages, and `--help` output.

Inspect its JSON output first. A user config binding wins over a default for that same action. If local evidence is incomplete or the app is a web app, search the web by the app's name, package, and homepage only. Do not send config text, help text, or a man page to a web search.

When local evidence does not show the key, look it up on the web before you call the file missing. Use the project's own pages or the source file that defines the keymap. For a website, use that site's own shortcut list, not the browser's. Write every key one of those sources states. A key you cannot point at there is omitted. Memory is not a source.

Do not set `source` to `user` until a person has checked the rows. `helper/shortcuts.py` runs `helper/shortcut_extractor.py` and web research for GUI, TUI, and web apps alike. When local extraction and web search still find no keymap, write `"sections": []` and leave `source` unset so the helper treats the app as verified with no keymap and stops repeating lookups. Any file you do write, including an empty `sections` list, is status `ready`.

Replace a wrong generated file from evidence and set `source` to `user` only after a person has checked it, or delete it so the next open can look it up. `lookup <key> --force`, and a right-click on the sheet header, replace the file even when `source` is `user`. Do that only when the person asked to drop their corrections.

Generated rows stay unverified until used. One generated file shipped `Ctrl + X Enter`, `Ctrl + X Ctrl + B`, and a scrolling section that does not exist. `tui:nvim` is read from Neovim. Do not write it by hand and do not look it up.

## Sections and rows

Group by the task the person is doing. Two to eight sections, short titles, most useful first, at most 60 shortcuts. Each section starts a new column. A long section continues to the right. One task is one section. One key is not a section.

Write a chord as Linux names joined by ` + ` (`Ctrl + Shift + T`). Write a sequence as typed (`g g`, `Ctrl + Space then c`). Put alternatives for the same action on one row with ` / `. Keep an action under 60 characters and write it in full. The horizontal sheet does not ellipsize a row.

A `/` that is itself a key stays on its own row. ` / ` between chords is the alternative mark, so `Super + Alt + /` and `Super + /` stay two rows or the slash key draws as a pipe. Never write `Arrows` or `Arrow key`; always write explicit directions such as `Left/Right/Up/Down`, `Left / Right / Up / Down`, or `(Left/Right/Up/Down)` inside a chord.

When Foot, Herdr, or the desktop takes a key, say that in the action. Do not list the host's key as this app's. Desktop binds stay on the Desktop tab.

A `--help` flag such as `-z` or `--undo` is a command-line option, not a key. Omit it.

## Completeness check

Do not stop after finding only the obvious top-level chords. Before finishing a sheet:

1. **Check all modes, views, and menus**: inspect main menus, toolbar/context actions, navigation/search modes, playback/editing modes, and secondary panes or dialogs in the extracted output or official docs.
2. **Cross-check extracted bindings against the final sheet**: compare every candidate from `python3 helper/shortcut_extractor.py <target> --json` against the rows you wrote so real shortcuts are not accidentally dropped. Only omit extracted items that are CLI flags, dead/internal bindings, duplicates, or low-value entries cut to stay within the 60-shortcut cap.
3. **Verify overrides and conflicts**: confirm that user config overrides replace defaults rather than duplicating them, and note any keys intercepted by the terminal, multiplexer, or desktop.

## Required validation gate

Before finishing, validate every created or edited shortcut file with the deterministic checker:

```bash
python3 scripts/check-shortcuts.py <file.json>
```

Fix every reported finding until the command exits `0`. Do not skip this check.

## Excuses that still ship invented keys

| Excuse | What is wrong |
| --- | --- |
| "An annotator obviously has Ctrl+Z" | A conventional chord is still a guess. It was not read from this app. |
| "verified: false keeps it honest" | The sheet has no such flag. The row is shown as the app's key. |
| "There is no local manual, so I stopped" | Run `helper/shortcut_extractor.py` first, then search the project's own docs or keymap on the web before concluding no keymap exists. |
| "An empty sheet is a failure" | Invented rows stick. An empty `sections` list is a valid verified result when no keymap exists and stops repeated lookups. |
| "source user means I wrote it" | `source: user` means a person checked it. A lookup will not replace it. |

## Signs the file is a guess

A key you cannot point at in `helper/shortcut_extractor.py` output, help, a man page, a config binding, or the project's own docs or keymap, including a page you opened on the web. A browser shortcut list used for a site. Fields named `verified`, `entries`, or `application`. `source: user` with no `checked` note. `source: user` on rows nobody has used. A source other than `user` or `bundled`. Two chords joined with ` / ` when one of the keys is `/`.
