---
kind: reference
status: active
last_verified: 2026-12-08
---

# Using the Panel

> Web version: [https://ntwest.github.io/omarchy-cheatsheet/use.html](https://ntwest.github.io/omarchy-cheatsheet/use.html)

Every panel control lives under `❖` `⌃` `⌥` so it never collides with desktop, multiplexer, or terminal bindings.

## Cheatsheet Guide

> [!NOTE]
> **Chords, Prefix Sequences, Hold Tags, and AltGr on ISO Keyboards**
>
>
> - **Chord:** Press keys together at the same time. Hold the modifiers, tap the final key, and release, as in `❖` `⌃` `⌥` `K`.
>
> - **Prefix sequence:** Tap a prefix chord, release it, and tap a second key, such as `⌃` `Space` then `v` in Herdr.
>
> - **Hold chord:** Keep holding the keys while the action stays active, as in push-to-talk dictation. These rows carry a muted Hold tag.
>
> - **AltGr & ISO keyboards:** On UK, German, French, Nordic, and other ISO layouts, the right Alt key acts as **AltGr**, labeled `⇨` for ISO Level 3 Shift, to type third-level characters like `@`, `[`, `]`, or `{`. The cheat sheet distinguishes `⌥` for Left Alt, `R⌥` for Right Alt when bound separately on ANSI layouts, and `⇨` for AltGr on ISO layouts. It binds bracket shortcuts to the two physical keys right of `P`, where `[` and `]` sit on a US keyboard, so you never have to hold AltGr. Held-key labels also adapt for QWERTY, QWERTZ, AZERTY, and ISO/AltGr layouts.
>

| Shortcut | Action | Details |
| --- | --- | --- |
| `❖` `⌃` `⌥` `K` | Toggle cheat sheet | Opens or closes the docked panel without moving focus. |
| `❖` `⌃` `⌥` `/` | Search shortcuts | Opens live search across all visible tabs; `↑`/`↓` navigate, `⎋` closes. |
| `❖` `⌃` `⌥` `⇥` `❖` `⌃` `⌥` `⇧` `⇥` | Next tab Previous tab | Cycles app tabs and Desktop, Window, Apps, System. Global tabs stay pinned when switching windows. |
| `❖` `⌃` `⌥` `Pg↑` `❖` `⌃` `⌥` `Pg↓` | Page up Page down | Scrolls rails or switches multi-column pages on top/bottom edges. |
| `❖` `⌃` `⌥` `L` | Cycle edge | Rotates panel through right → top → left → bottom. |
| `❖` `⌃` `⌥` `⇧` `L` | Next monitor | Moves the panel to the next connected monitor and pins it there. |
| `❖` `⌃` `⌥` `=` `❖` `⌃` `⌥` `-` `❖` `⌃` `⌥` `0` | Wider / Taller Narrower / Shorter Reset size | Resizes width on left or right rails across `210–640 px` (capped at 45% of screen width), and height on top or bottom edges across `180–640 px` (capped at 50% of screen height). Saved per orientation. |
| `❖` `⌃` `⌥` `⌫` | Toggle transparency | Switches the card background between solid and translucent at `0.78` alpha. Saved in preferences. |
| `❖` `⌃` `⌥` `O` | All chords / common chord | Toggles alternate bindings on actions that have multiple chords. |
| `❖` `⌃` `⌥` `G` | Group / ungroup options | Collapses related keys such as `←` `↓` `↑` `→` or `1–9` into compact rows. |
| `❖` `⌃` `⌥` `H` | Highlight held keys | Toggles real-time keycap highlighting via Hyprland's Lua hook. |
| `❖` `⌃` `⌥` `I` `❖` `⌃` `⌥` `⇧` `I` | Toggle Cheatsheet Guide Toggle Key Reference | Independently hides or restores the Cheatsheet Guide and the Key Reference legend. |
| `❖` `⌃` `⌥` `P` | Toggle paging hints | Shows or hides the `more above` / `more below` indicators. |
| `❖` `⌃` `⌥` `A` | Keep Tab on Switch | Locks the selected shared/global tab across focus changes. |
| `❖` `⌃` `⌥` `U` `❖` `⌃` `⌥` `⇧` `U` | Update app keys Customize with agent | Launches an interactive `omarchy-agent-prompt` session to refresh the focused app's shortcuts, or opens your agent pre-loaded with the customization skill so you can tell it what to change. |
| `❖` `⌃` `⌥` `⇧` `/` | Open cheatsheet manual | Opens this companion manual in an Omarchy webapp window. |
| `❖` `⌃` `⌥` `⇧` `K` | Cheatsheet Configuration | Opens the centered [Cheatsheet Configuration](configure.md) menu. |
| `❖` `⌃` `⌥` `V` `❖` `⌃` `⌥` `J` | Toggle Dock visibility Cycle Dock position | Optional bindings installed by [Install Default + Dock Bindings](configure.md). |

![Cropped close-up of the Omarchy Cheatsheet live search bar and shortcut columns](../../site/assets/panel-search.png)

*Press `❖` `⌃` `⌥` `/` to filter shortcuts, keys, and actions across every visible tab.*

![Right-docked vertical Omarchy Cheatsheet rail with Key Reference and Cheatsheet Guide expanded](../../site/assets/panel-right.png)

*Right-edge vertical rail cycled with `❖` `⌃` `⌥` `L` and the full Cheatsheet Guide expanded with `❖` `⌃` `⌥` `I`.*

## Key Symbols & Hover Tooltips

Find every compact keycap symbol in the **Key Reference** under the left menu on this site or in the panel's **KEY REFERENCE** bar. Press `❖` `⌃` `⌥` `⇧` `I` to toggle that bar. For mouse-hover key names inside the live panel, enable [Cheatsheet Configuration → Key Symbol Hover Tooltips](configure.md), which defaults to **Off**.

## Grouped Options & All Chords

The panel groups related shortcuts by default into one compact row separated by a vertical divider `|` so more actions fit without scrolling. Examples include *Previous / next tab*, *Zoom out / in*, and *Cycle layout / back*.

- Press `❖` `⌃` `⌥` `G` for **Group / Ungroup Options** to expand every grouped row into individual lines.
- Press `❖` `⌃` `⌥` `O` for **Show All Chords / Common Chord** to view every alternate binding on actions with multiple chords.

## Held-Key Highlighting

While the panel is open, `ui/HeldKeys.lua` lights up matching keycaps in real time. Keycaps switch to the accent highlight as soon as **all modifier keys of a chord are held**, before you tap the final key:

![Close-up comparing four held-key states: key not down, partial modifiers held, all chord modifiers held ready for the final key, and full chord pressed](../../site/assets/held-key-states.png)

***Keycap highlight states:** 1. resting when not pressed; 2. foreground highlight while holding only some modifiers; 3. **accent highlight as soon as all chord modifiers are held** so you can scan which final key to tap; 4. full chord matched when the compositor exposes synchronous Lua lock state.*

> [!NOTE]
> **Final key lighting requires synchronous compositor lock state:** On Hyprland versions without `hl.is_locked()` or `hl.is_session_locked()` (including v0.57.2), `ui/HeldKeys.lua` never attaches an `input.keyboard.key` listener so lock-screen keystrokes cannot be captured. Instead, it polls `hl.is_key_down()` only for `❖` Super, `⌃` Ctrl, and `⌥` Alt (plus `⇧` Shift when held with one of them). Modifier highlights (states 1–3) work normally, while the final key in a chord will not light up until and unless Hyprland adds synchronous Lua lock-state support, at which point full-key highlighting enables automatically.

On Hyprland versions that expose synchronous Lua lock state, the hook also reconciles real hardware key state via `hl.is_key_down()` on layer open and close so launcher overlays like Walker or Emojis never leave stale highlights, ref-counts non-modifier repeats cleanly under `fcitx5`, and adapts letters and punctuation for QWERTY, QWERTZ, AZERTY, and ISO/AltGr layouts.

Push-to-talk and hold-to-activate bindings render with a dedicated muted Hold prefix so they stand apart from tap chords.

## Manual & App Docs Links

- **Omarchy Manual deep-links:** Hover any row or section on the Desktop, Window, Apps, or System tabs to see a doc indicator. Click it to open the exact `omarchy.org/manual/<page>/#<anchor>` section in a single reused Omarchy webapp window.
- **App documentation links:** Bundled apps with a verified `docsUrl` show a **Docs** link in the tab header and clickable section headers that jump straight to upstream keybinding docs.

## Dock & Notifications

Hyprland retiles windows cleanly around the cheatsheet panel because the panel reserves an exclusive tiled strip with `ExclusionMode.Auto`. Place the cheat sheet and Omarchy Dock on different edges, such as the dock on the bottom and the cheat sheet on the right rail, so both stay visible without crowding each other:

![Omarchy desktop showing Omarchy Dock visible along the bottom edge while the Cheat Sheet panel is docked cleanly along the right rail](../../site/assets/panel-dock-interaction.png)

*Omarchy Dock sits along the bottom edge while the Cheat Sheet docks on the right rail. Press `❖` `⌃` `⌥` `L` to cycle the cheat sheet edge or `❖` `⌃` `⌥` `J` to cycle the dock edge.*

- **Omarchy dock on the same edge:** `omarchy-dock` floats without an exclusive zone, so Hyprland pushes it inward if both share an edge. Cycle the cheat sheet with `❖` `⌃` `⌥` `L`, or cycle the dock with `❖` `⌃` `⌥` `J`, which automatically skips the edge holding `omarchy bar`.
- **Notifications:** `omarchy-notifications` anchors to the top-right corner, so docking on the bottom, left, or top avoids overlap during heavy alert bursts.

> [!TIP]
> **Next: [App Shortcuts & Updates →](apps.md)**
>
> Learn how nested terminal and web app detection works, how personal overrides stay safe, and how `❖` `⌃` `⌥` `U` refreshes shortcuts interactively.
