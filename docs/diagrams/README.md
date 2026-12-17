---
kind: reference
status: active
last_verified: 2026-12-16
---

# Architecture diagrams

## Agent Index

- **Kind:** reference
- **Status:** active
- **Last verified:** 2026-12-16
- **Read when:** looking up C4 or sequence diagrams for `ntw.cheatsheet`, updating `docs/diagrams/*.puml`, or checking which source files each diagram tracks.
- **Search terms:** diagrams, C4, context, container, sequence, PlantUML, SVG, lookup flow.

## Pictures

| File | Zoom / Kind | Links to | Source files tracked |
| --- | --- | --- | --- |
| [context.puml](context.puml) / [context.svg](context.svg) | C4 System Context | [container.svg](container.svg) | `manifest.json`, `Panel.qml`, `service/ShortcutService.qml`, `helper/shortcuts.py`, `helper/agent_lookup.py`, `helper/shortcut_extractor.py`, `helper/lock_watcher.py`, `ui/HeldKeys.qml` |
| [container.puml](container.puml) / [container.svg](container.svg) | C4 Container | [context.svg](context.svg) | `Panel.qml`, `ui/*.qml`, `ui/HeldKeys.lua`, `scripts/runtime_bindings.py`, `lib/*.js`, `service/*.qml`, `helper/shortcuts.py`, `helper/agent_lookup.py`, `helper/shortcut_extractor.py`, `helper/lock_watcher.py` |
| [lookup-sequence.puml](lookup-sequence.puml) / [lookup-sequence.svg](lookup-sequence.svg) | Sequence diagram | — | `service/ShortcutService.qml`, `helper/shortcuts.py`, `helper/shortcut_extractor.py`, `helper/agent_lookup.py` |

Shared C4 aliases and labels live in [names.puml](names.puml). Render all pictures from `docs/diagrams/` with:

```bash
plantuml -failfast2 -tsvg context.puml container.puml lookup-sequence.puml
```

For full prose context and text alternatives, see [the architecture guide](../architecture.md).
