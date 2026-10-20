# ntw.cheatsheet

A narrow rail docked to the right edge showing keyboard shortcuts for whatever
window has focus. Built to learn shortcuts by keeping them visible while
working, rather than stopping to look them up.

Built 2026-09-20 on office-tower-omarchy (Omarchy, Hyprland 0.56.2, Quickshell).
Working and in daily use.

```
┌──────────────────────────┬──────┐
│                          │ Codex│   SUPER + SHIFT + K
│  your windows retile     │ ──── │
│  into the remaining 90%  │ Enter│
│                          │  send│
└──────────────────────────┴──────┘
```

## Why this exists rather than an upstream plugin

Two third-party plugins each covered half the problem:

- **`funcoder.app-shortcuts`** has the hard part — working out what the focused
  window actually *is* and what its shortcuts are — but renders its own centred
  overlay card.
- **`gshulga.side-panel`** has the docked edge panel with a real layer-shell
  exclusive zone, but hosts other plugins' pages rather than supplying content.

They do not compose. app-shortcuts declares `kinds: ["overlay", "service"]` and
maps its own `PanelWindow`, and side-panel's `docs/automatic-embedding.md` lists
exactly that as a **non-goal**: it can only embed a plugin publishing an
explicit `sidePanelPage` entry point, or adapt one built on Omarchy's standard
`KeyboardPanel`. Wayland will not let it reparent a mapped surface.

So this is a thin view layer over app-shortcuts' engine, published in both
shapes:

| Entry point | File | Used by |
|---|---|---|
| `panel` | `Panel.qml` | its own right-docked layer surface — what's in use |
| `sidePanelPage` | `SidePanelPage.qml` | embedding as a page in `gshulga.side-panel` |

**It duplicates none of the detection logic.** All content comes from the helper.

## How content is resolved

One call does everything:

```bash
~/.config/omarchy/plugins/funcoder.app-shortcuts/shortcuts.py current
```

It returns a `layers` array (innermost program first) plus `hyprland` holding
your live bindings. The rail draws one tab per layer, Hyprland last.

Layers matter for terminals. Focus a terminal running a multiplexer running an
editor and you get the thing you are actually looking at, not `foot`:

```
[ Claude Code ] [ herdr ] [ Hyprland ]
```

The inner program is not a child of the terminal window — herdr's server owns
the pane — so it has to be asked for, via `herdr pane process-info` or tmux
`#{pane_current_command}`, per the `MULTIPLEXERS` table in the helper.

Detection also handles web apps by site (YouTube shows YouTube's keys, not
Chromium's), desktop apps by window class via `.desktop`, and unknown apps by
asking the Claude CLI once and caching the answer offline.

Library: `~/.local/share/funcoder-app-shortcuts/shortcuts/`.

## ⚠ Generated shortcuts are not trustworthy by default

A Claude-generated entry can invent bindings. `tui_claude.json` was replaced by
hand on 2026-09-20 after the generated version made up `Ctrl+X Enter`,
`Ctrl+X Ctrl+B` and an entire scrolling section that does not exist.

**Treat any generated entry as unverified until you have used it.** To pin a
corrected one, write the file with `"source": "user"` — both `needs_lookup()`
and `native_stale()` return false for it, so it is never overwritten:

```bash
$EDITOR ~/.local/share/funcoder-app-shortcuts/shortcuts/tui_<name>.json
```

## ⚠ app-shortcuts here is a local fork

`~/.config/omarchy/plugins/funcoder.app-shortcuts/` is a git clone of
`github.com/funcoder/omarchy-app-shortcuts` sitting on branch
**`keys-arrays-and-nesting`**, three commits ahead of upstream:

```
911cd0e  Give each layer its own tab in the sheet
f78297a  Show the program inside a multiplexer as its own layer
6640312  Parse multi-key bindings and punctuation keys from configs
```

The layer support this rail depends on lives in those commits. They have **not
been offered upstream yet** — still to do. Copies are in
`~/patches/funcoder-app-shortcuts/*.patch`.

**Rebase this branch before pulling from origin**, and do not let
`omarchy plugin update` run over it unexamined.

## Keys

All six are global Hyprland binds in `~/.config/hypr/bindings.lua`.

| Key | Does |
|---|---|
| `SUPER + SHIFT + K` | toggle the rail |
| `SUPER + SHIFT + BACKSLASH` | next tab |
| `SUPER + SHIFT + PAGE_DOWN` | page down |
| `SUPER + SHIFT + PAGE_UP` | page up |
| `SUPER + CTRL + SHIFT + K` | cycle right → top → bottom |
| `SUPER + CTRL + SHIFT + BACKSLASH` | expand/collapse options |

Mouse works directly — the surface masks no pointer input. Left-click the header
cycles tabs, **right-click forces a fresh lookup**, clicking a pill selects it,
wheel scrolls.

The reference icons and control hints use the same keycaps as shortcut rows.
Collapsed rows use digit ranges such as `1–9` and `1–5`. Desktop collapses
complete number, direction, navigation, size, and related action families too.
Expand options to show their individual actions and alternate bindings.
Incomplete families and custom bindings stay explicit.

### Remembered tabs

The rail remembers your chosen tab for each window and, within herdr, for each
pane. Returning to that window or pane restores its choice. Window title changes
and reordered app layers preserve the selection. Desktop stays Desktop.

If the chosen app tab disappears, the rail uses its normal fallback until that
tab returns. Choices survive closing and reopening the rail, and are shared
with the embedded side-panel page. They reset when the shell restarts.

Herdr pane identity comes from the server's focused-pane snapshot. If that
query is unavailable, shortcuts still display, but the rail does not save an
ambiguous pane choice. Choices for closed windows are discarded.

### Why the keys are global binds

The rail sets `WlrKeyboardFocus.None` deliberately: it describes the window you
are already typing in, so taking focus would change the very thing it reports.
The consequence is that it cannot hear a keypress, so each key is a Hyprland
bind routed back through the shell IPC:

```bash
omarchy-shell shell call ntw.cheatsheet switchTab '{}'
```

`callIfLoaded` only routes while the panel is loaded — exactly when switching
tabs means anything. Returns `ok`, or `unknown` when closed.

Note there are **two instances** of the rail: the docked `Panel.qml` and the
side-panel page. The Hyprland binds reach only the docked one.

### Rebinding

**The hint line under the tabs reads your live bindings**, so rebinding
relabels the rail automatically. It looks each key up by *binding description* —
`"Cheat sheet"`, `"Cheat sheet: next tab"`, `"Cheat sheet: page up"`,
`"Cheat sheet: page down"`, `"Cheat sheet: cycle edge"`, and
`"Cheat sheet: extra options"` — in the Hyprland bindings it already fetched
(`keysFor()` in `CheatSheet.qml`).

Change the keys freely; **keep those description strings in sync** or the hints
silently fall back to hardcoded defaults.

Previously verified by temporarily rebinding next-tab to
`SUPER+SHIFT+CTRL+BACKSLASH`; the hint followed, then the binding was reverted.
That chord is now assigned to expand/collapse options.

## What updates when you rebind something else

`shortcuts.py` re-runs `omarchy menu keybindings --print` on **every** call, so
nothing caches your Hyprland config.

| Change | Picked up |
|---|---|
| Hyprland binds (`bindings.lua`) | Automatically, next refresh |
| Neovim keymaps | Automatically — `tui:nvim` is a `NATIVE` source, fingerprinted, re-read from nvim |
| A terminal program's config, e.g. `~/.config/herdr/config.toml` | Automatically — `config_fingerprint()` mtimes `~/.config/<cmd>/**`, `<cmd>.toml`, `<cmd>.conf`, `~/.<cmd>rc` |
| Shortcuts inside a **GUI** app (Brave, VS Code, Signal) | **No** — right-click the header to force a re-lookup |
| A hand-written `"source": "user"` file | Never overwritten |

Refresh happens on focus change (250ms debounce), on open, and every 2s while a
background lookup is pending. herdr switches workspaces, tabs and panes inside one
terminal window, which Hyprland never sees as a focus change, so while the rail is
open it also subscribes to herdr's socket API (`$HERDR_SOCKET_PATH`, else
`~/.config/herdr/herdr.sock`; `events.subscribe` for `workspace.focused`,
`tab.focused`, `pane.focused`, `pane.agent_detected` and `pane.exited`). Each event
goes through the same debounce. If herdr's server is not running it retries every
5s. tmux has no equivalent here: a tmux window or pane switch is only picked up on
the next focus change.

## Configuration

Width is a fraction of the screen, clamped between `Style.space(210)` and
`Style.space(420)`:

```bash
omarchy-shell shell summon ntw.cheatsheet '{"widthFraction":0.14}'
```

Default `0.10`. On a 2560px monitor that is 256px, and Hyprland retiles windows
to end at x=2292 rather than covering them.

## Gotchas

**Editing this plugin's QML needs a full `omarchy-restart-shell`.** The shell
logs `Local plugin changed, reloading: ntw.cheatsheet`, but Qt caches QML
compilation units by URL and the reload can keep running the *previous* file.
Edits appear to do nothing and new `console.log` lines never print — a
`Component.onCompleted` log never fired while the plugin's own strings were
plainly on screen. side-panel dodges the same cache with `?sidePanelEpoch=N`.

**`Item` already declares `layer` as FINAL.** A QML property named `layer` fails
with "Cannot override FINAL property" and the whole type silently becomes
unavailable — the rail just does not load. Avoid `on`-prefixed property names
for the same class of reason.

**Do not chain a derived binding off another `var` property holding a JS
object.** The dependent binding does not reliably see it change. Two siblings
reading the same one disagreed within a single call, so every tab drew the same
list. Each derived property now reads `tab` and `layers` directly through a
plain `layerAt()` helper.

**`BorderSurface.padding` does not inset children.** It only computes
`contentLeftInset` / `contentTopInset` / etc. as readonly values; a child using
`anchors.fill: parent` ignores padding and sits flush against the border.
`Panel.qml` anchors to the four insets explicitly.

**Do not index `tabs` directly in a binding.** `text: root.tabs[root.tab]` binds
`undefined` for a frame whenever the chain gets shorter than the current tab —
leaving a terminal running herdr drops three tabs to two while `tab` is still 2 —
and QML logs `Unable to assign [undefined] to QString`. Read it through
`currentTabName`, which applies the same bounds guard as `layerAt()`.

**The helper can take seconds.** A refresh that arrives mid-call is queued through
`refreshQueued` rather than dropped; otherwise, reopening could leave stale content
displayed. Current-helper requests stop after 15 seconds, and herdr pane queries stop
after 2 seconds. Launch failures, nonzero exits, empty output, and malformed shortcut
data produce a visible error. A later focus change or reopening retries the request.

## Logs

```bash
qs log "$(ls -t /run/user/1000/quickshell/by-id/*/log.qslog | head -1)" -t 2000 | grep -i cheatsheet
```

Same lines reach journald as `omarchy-shell[pid]: DEBUG qml:`. Helper stderr
surfaces as `ntw.cheatsheet: …`.

Read the loaded version, edge, tab, scroll position, row count, and error state
without changing the panel:

```bash
omarchy-shell shell call ntw.cheatsheet status '{}'
```

## Files

```
~/.config/omarchy/plugins/ntw.cheatsheet/
├── manifest.json        kinds:["panel"], keepLoaded, both entry points
├── CheatSheet.qml       shared renderer — tabs, hints, and section layouts
├── service/
│   ├── qmldir           registers the shared service singleton
│   ├── ShortcutService.qml  helper requests, focus events, polling, snapshots
│   └── HelperRequest.qml    bounded subprocess requests and completion errors
├── ShortcutTransforms.js   pure grouping, filtering, and key formatting
├── HelperResponse.js    helper JSON parsing and layer normalization
├── RuntimePaths.js      shared configuration-root and socket path rules
├── ViewportPaging.js    paging bounds relative to the current scroll origin
├── ShortcutRow.qml      shared shortcut-row rendering for both layouts
├── KeyCombo.qml         individual keycaps and grouped alternatives
├── KeyLegend.qml        wrapping reference icons with keycaps
├── TabMemory.js         session choices by window, herdr pane, and tab identity
├── Panel.qml            standalone right-docked layer surface
├── SidePanelPage.qml    embeddable page for gshulga.side-panel
└── README.md
```

Both entry points share one helper pipeline and one herdr event subscription.
Each renderer keeps its own tab, scroll position, and expanded-options state.
Both layouts derive their rows from one section model per renderer.

Outside this directory:

- `~/.config/hypr/bindings.lua` — the six binds
- `~/.config/omarchy/shell.json` — `plugins[]` entry; the side-panel bar widget
  carries `edge: right`, `layoutMode: reserve`
- `~/patches/funcoder-app-shortcuts/` — the three fork patches

## Side panel

`gshulga.side-panel` is installed and set to the right edge in reserve mode, and
this plugin publishes the `sidePanelPage` entry point it needs. The manifest
resolves to
`file:///home/ntw/.config/omarchy/plugins/ntw.cheatsheet/SidePanelPage.qml`.

**Not exercised end to end** — adding the page needs `Alt+E` edit mode inside
the panel. The standalone `Panel.qml` is what is used day to day.

## Also tried

**`slw.keyarchy`** — teaches the shortcut for actions you just did with the
mouse. Good idea, **uninstalled 2026-09-20 because it did not work**: its
Hyprland Lua shim gated all writes on an `os.execute` return value, and inside
Hyprland's embedded Lua `os.execute` *always* fails with ECHILD even though the
command runs. `writes_enabled` was false for the whole session, so the keypress
beacon was never written and it taught back shortcuts that had just been
pressed. It looked healthy because the same file evaluated outside Hyprland
could write.

A patch and full write-up are in **`docs/upstream/keyarchy-os-execute.md`**, still
to be filed at `github.com/seth-wood/keyarchy`. The shim and its `require` line were
cleanly removed; lesson history is kept at `~/.local/state/keyarchy/` in case it
is ever reinstalled.

**`justarieldotcom/omarchy-hotkey-hints`** — which-key style: hold a modifier to
see what branches off it. Not installed; a different shape to this one, worth a
look if learn-while-pressing appeals more than a persistent rail.

## Uninstall

```bash
omarchy plugin remove ntw.cheatsheet
# then drop the six "Cheat sheet" binds from ~/.config/hypr/bindings.lua
hyprctl reload
```

The content engine and side panel are independent and can stay.

## Standalone repository

See [installation and extraction](EXTRACTION.md) for this checkout's tests,
installer, preserved history, and completed machine integration.
