---
kind: decision
status: active
date: 2026-12-06
last_verified: 2026-12-15
---

# 0002: Follow omarchy-default-agent with a two-pass grounded lookup

## Agent Index

- **Kind:** decision
- **Status:** active
- **Last verified:** 2026-12-15
- **Read when:** changing agent resolution in `agent_lookup.py`, editing Pass 1 / Pass 2 lookup flags or prompts, or modifying how `shortcut_extractor.py` feeds the agent.
- **Search terms:** ADR 0002, omarchy-default-agent, two-pass lookup, grounded lookup, prompt injection, no yolo flags, shortcut_extractor, agent_lookup.

## Context

When a focused app is not covered by a user override or bundled `library/` file, `shortcuts.py` looks up its shortcuts asynchronously. Earlier lookup designs had two failure modes:

1. **Hardcoded agent assumption:** Assuming `claude` was always installed and configured broke on Omarchy setups using `codex`, `grok`, `agy`, `opencode`, `pi`, `omp`, `copilot`, `cursor-agent`, `qwen`, or `kimi`, and ignored Omarchy's active agent account home (`omarchy-agent-account-home`).
2. **Hallucination and prompt-injection exposure:** Letting an LLM invent shortcuts from memory produced fake bindings, while feeding untrusted local files (man pages, `--help` output, third-party READMEs, parsed configs) into a tool-enabled or unrestricted ("yolo") agent invocation would create an indirect prompt-injection vector with shell/filesystem access.

## Decision

Resolve the headless CLI agent dynamically and split unknown-app research into a deterministic extractor plus a two-pass grounded lookup (`agent_lookup.py` + `shortcut_extractor.py`):

1. **Agent resolution (`resolve_agent`):** Honor explicit `agent` in `~/.local/share/omarchy-cheatsheet/config.json`; when `"auto"` (the default), query `omarchy-default-agent` (falling back to `$XDG_CONFIG_HOME/omarchy/defaults/agent`), then fall back across `SUPPORTED_AGENTS`. Honor Omarchy's account home via `OMARCHY_AGENT_<NAME>_HOME` or `omarchy-agent-account-home`, and never forward a `claude-*` model ID to a non-Claude agent.
2. **Deterministic local extraction (`shortcut_extractor.py`):** Before invoking any LLM, extract local evidence deterministically from `.desktop` entries, `pacman` package ownership/docs, Qt/QML and ELF resources, GTK `.ui`/`.gresource`/accels, KDE KXMLGUI `*ui.rc`/`*rc`, user/system configs (with secret filtering), man pages, and `--help` output.
3. **Pass 1 — Local evidence with tools disabled:** If local evidence exists, invoke the agent with **all tools disabled** (e.g. `--tools ""`, `--no-tools`, `--max-tool-calls 0`, `--mode plan`/`ask`, `-s read-only`) and strict instructions to treat all tagged evidence as untrusted data and return an empty `sections` array rather than guessing.
4. **Pass 2 — Web-only fallback with identity only and no unrestricted yolo flags:** Only if Pass 1 returns empty `sections` and `app.kind != "shell"`, invoke the agent a second time passing **only the app's identity** (no local file contents, no window title) with read-only / web-only flags (e.g. Claude `--tools WebFetch,WebSearch --allowedTools WebFetch,WebSearch`, Codex `-s read-only`, Copilot `--allow-all-urls`) and **never** unrestricted execution flags (no `--dangerously-skip-permissions`, `--yolo`, or shell-write permissions).

## Consequences

- **Grounded output:** Local configs and UI definitions are organized without guessing, and user bindings (`<user-keybindings>`) take priority over extracted defaults.
- **Prompt-injection containment:** Untrusted local text never reaches a tool-enabled agent session; Pass 2 never receives local file contents or shell/filesystem write permissions.
- **Multi-agent portability:** Users switching their Omarchy default agent (`omarchy default agent <name>`) get cheat-sheet lookups automatically without editing plugin config.
- **Accepted cost:** `agent_lookup.py` must maintain per-agent CLI flag builders and JSON envelope unwrapping for 11 supported CLIs, and some agents without headless web-fetch flags return empty sections on Pass 2 rather than guessing.
- **Revisit condition:** Revisit if an agent CLI changes its headless flags or if Omarchy adds a unified headless prompt runner across all supported agents.

## Amendment (2026-12-08)

Security hardening narrowed headless `SUPPORTED_AGENTS` in `helper/agent_lookup.py` from 11 CLIs to the 5 CLIs with enforced tool-free isolation (`claude`, `grok`, `pi`, `omp`, `qwen`), and restricted Pass 2 headless web-only lookups to `claude` and `grok` (`pi`, `omp`, and `qwen` run tool-free Pass 1 only). Agents whose headless flags do not guarantee tool-free/web-only isolation across versions (`codex`, `agy`, `opencode`, `copilot`, `cursor-agent`, `kimi`) are disabled for headless lookups and instead run via interactive `omarchy-agent-prompt` (`interactive-update` / `interactive-customize`). Background `relookup` from the panel was also removed so all agent invocations are explicitly user-initiated.

## Supersedes / Superseded-by

- Supersedes: none (replaces the earlier Claude-only lookup assumption; documented in [the architecture guide](../architecture.md)).
- Superseded-by: none.
