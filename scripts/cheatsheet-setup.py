#!/usr/bin/env python3
"""User-friendly setup, customization, and health check CLI for omarchy-cheatsheet."""

from __future__ import annotations

import argparse
import contextlib
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
LIBRARY_DIR = REPO_ROOT / "library"
CHECK_SHORTCUTS_SCRIPT = REPO_ROOT / "scripts" / "check-shortcuts.py"
EXTRACTOR_SCRIPT = REPO_ROOT / "helper" / "shortcut_extractor.py"
DEFAULT_OMARCHY_BINDINGS_DIR = Path("/usr/share/omarchy/default/hypr/bindings")

DEFAULT_PREFIX = "SUPER + CTRL + ALT"
CHEATSHEET_KEYBOARD_FILENAME = "cheatsheet-keyboard.lua"
CHEATSHEET_KEYBOARD_HEADER = "-- Managed by scripts/cheatsheet-setup.py"
BLOCK_START = "-- >>> ntw.cheatsheet"
BLOCK_END = "-- <<< ntw.cheatsheet"
REBINDS_BLOCK_START = "-- >>> ntw.cheatsheet.rebinds"
REBINDS_BLOCK_END = "-- <<< ntw.cheatsheet.rebinds"
REBINDS_OVERLAY_BLOCK_START = "-- >>> ntw.cheatsheet.rebinds.overlay"
REBINDS_OVERLAY_BLOCK_END = "-- <<< ntw.cheatsheet.rebinds.overlay"
HERDR_BLOCK_START = "-- >>> ntw.cheatsheet.herdr"
HERDR_BLOCK_END = "-- <<< ntw.cheatsheet.herdr"
HERDR_MANAGED_MARKER = "# >>> ntw.cheatsheet.herdr"
HERDR_LAUNCHER_SOURCE = REPO_ROOT / "scripts" / "cheatsheet-herdr"

RECOMMENDED_REBINDS_LUA = """-- Managed by scripts/cheatsheet-setup.py rebinds
-- Layered modifier pattern: move conflicting Alt / Ctrl+Alt desktop chords onto SUPER
-- so terminal multiplexers (Herdr/tmux) and coding agents keep clean Ctrl/Alt namespaces.
local function bind(keys, description, action, options)
  hl.unbind(keys)
  o.bind(keys, description, action, options)
end

-- Release chords owned by apps and multiplexers.
for _, keys in ipairs({
  "ALT + TAB", "ALT + SHIFT + TAB",
  "CTRL + ALT + TAB", "CTRL + ALT + SHIFT + TAB",
  "CTRL + ALT + DELETE",
}) do
  hl.unbind(keys)
end

-- Move window, workspace, monitor, group, and resize controls onto SUPER.
local function cycle(next_window)
  return function()
    hl.dispatch(hl.dsp.window.cycle_next({ next = next_window }))
    hl.dispatch(hl.dsp.window.bring_to_top())
  end
end

bind("SUPER + TAB", "Next window in current workspace", cycle(true))
bind("SUPER + SHIFT + TAB", "Previous window in current workspace", cycle(false))
bind("SUPER + Page_Up", "Previous workspace", hl.dsp.focus({ workspace = "e-1" }))
bind("SUPER + Page_Down", "Next workspace", hl.dsp.focus({ workspace = "e+1" }))
bind("SUPER + CTRL + Page_Up", "Previous monitor", hl.dsp.focus({ monitor = "-1" }))
bind("SUPER + CTRL + Page_Down", "Next monitor", hl.dsp.focus({ monitor = "+1" }))
bind("SUPER + ALT + DELETE", "Close all windows", "omarchy-hyprland-window-close-all")

bind("SUPER + bracketleft", "Move window earlier within group",
  hl.dsp.group.move_window({ forward = false }))
bind("SUPER + bracketright", "Move window later within group",
  hl.dsp.group.move_window({ forward = true }))

bind("SUPER + CTRL + SHIFT + LEFT", "Resize window left by 20 pixels",
  hl.dsp.window.resize({ x = -20, y = 0, relative = true }), { repeating = true })
bind("SUPER + CTRL + SHIFT + RIGHT", "Resize window right by 20 pixels",
  hl.dsp.window.resize({ x = 20, y = 0, relative = true }), { repeating = true })
bind("SUPER + CTRL + SHIFT + UP", "Resize window up by 20 pixels",
  hl.dsp.window.resize({ x = 0, y = -20, relative = true }), { repeating = true })
bind("SUPER + CTRL + SHIFT + DOWN", "Resize window down by 20 pixels",
  hl.dsp.window.resize({ x = 0, y = 20, relative = true }), { repeating = true })
"""

SUPER_K_TAKEOVER_LUA = """
-- Swap Super + K to toggle Omarchy Cheatsheet and move Omarchy's built-in
-- Keybindings menu to Super + Ctrl + Alt + K.
bind("SUPER + K", "Cheat sheet", "omarchy-shell shell toggle ntw.cheatsheet '{}'")
bind("SUPER + CTRL + ALT + K", "Keybindings", { menu = "learn.keybindings" })
"""

MODIFIER_ALIASES: dict[str, str] = {
    "SUPER": "SUPER",
    "MOD4": "SUPER",
    "META": "SUPER",
    "WIN": "SUPER",
    "CTRL": "CTRL",
    "CONTROL": "CTRL",
    "ALT": "ALT",
    "MOD1": "ALT",
    "SHIFT": "SHIFT",
}

BINDING_SPECS: tuple[tuple[str, str, str], ...] = (
    ("K", "Cheat sheet", "omarchy-shell shell toggle ntw.cheatsheet '{}'"),
    (
        "SLASH",
        "Cheat sheet: search",
        "omarchy-shell shell call ntw.cheatsheet toggleSearch '{}'",
    ),
    (
        "TAB",
        "Cheat sheet: next tab",
        "omarchy-shell shell call ntw.cheatsheet switchTab '{}'",
    ),
    (
        "SHIFT + TAB",
        "Cheat sheet: previous tab",
        "omarchy-shell shell call ntw.cheatsheet previousTab '{}'",
    ),
    (
        "PAGE_UP",
        "Cheat sheet: page up",
        "omarchy-shell shell call ntw.cheatsheet pageUp '{}'",
    ),
    (
        "PAGE_DOWN",
        "Cheat sheet: page down",
        "omarchy-shell shell call ntw.cheatsheet pageDown '{}'",
    ),
    (
        "L",
        "Cheat sheet: cycle edge",
        "omarchy-shell shell call ntw.cheatsheet cycleEdge '{}'",
    ),
    (
        "SHIFT + L",
        "Cheat sheet: next monitor",
        "omarchy-shell shell call ntw.cheatsheet cycleMonitor '{}'",
    ),
    (
        "equal",
        "Cheat sheet: widen",
        "omarchy-shell shell call ntw.cheatsheet widen '{}'",
    ),
    (
        "minus",
        "Cheat sheet: narrow",
        "omarchy-shell shell call ntw.cheatsheet narrow '{}'",
    ),
    (
        "0",
        "Cheat sheet: reset size",
        "omarchy-shell shell call ntw.cheatsheet resetSize '{}'",
    ),
    (
        "O",
        "Cheat sheet: all chords",
        "omarchy-shell shell call ntw.cheatsheet toggleAllChords '{}'",
    ),
    (
        "G",
        "Cheat sheet: group options",
        "omarchy-shell shell call ntw.cheatsheet toggleGrouping '{}'",
    ),
    (
        "H",
        "Cheat sheet: highlight keys",
        "omarchy-shell shell call ntw.cheatsheet toggleKeyHighlights '{}'",
    ),
    (
        "I",
        "Cheat sheet: show or hide guide",
        "omarchy-shell shell call ntw.cheatsheet toggleHelp '{}'",
    ),
    (
        "SHIFT + I",
        "Cheat sheet: show or hide key reference",
        "omarchy-shell shell call ntw.cheatsheet toggleKeyReference '{}'",
    ),
    (
        "P",
        "Cheat sheet: toggle paging hints",
        "omarchy-shell shell call ntw.cheatsheet togglePagingHints '{}'",
    ),
    (
        "A",
        "Cheat sheet: keep tab",
        "omarchy-shell shell call ntw.cheatsheet toggleKeepTab '{}'",
    ),
    (
        "U",
        "Cheat sheet: update app keys",
        "omarchy-shell shell call ntw.cheatsheet updateAppKeys '{}'",
    ),
    (
        "SHIFT + U",
        "Cheat sheet: customize with agent",
        "omarchy-shell shell call ntw.cheatsheet customizeWithAgent '{}'",
    ),
    (
        "BACKSPACE",
        "Cheat sheet: toggle transparency",
        "omarchy-shell shell call ntw.cheatsheet toggleTransparency '{}'",
    ),
    (
        "SHIFT + SLASH",
        "Cheat sheet: open manual",
        "omarchy-shell shell call ntw.cheatsheet openManual '{}'",
    ),
    (
        "SHIFT + K",
        "Cheat sheet: configure",
        "omarchy-shell shell call ntw.cheatsheet configure '{}'",
    ),
)

ISO_KEY_OVERRIDES: dict[str, str] = {
    "SLASH": "S",
    "SHIFT + SLASH": "SHIFT + S",
    "equal": "RIGHT",
    "minus": "LEFT",
    "0": "HOME",
}

ANSI_LAYOUTS: frozenset[str] = frozenset({"us", "gb", "uk", "ie"})

DOCK_BINDING_SPECS: tuple[tuple[str, str, str], ...] = (
    (
        "V",
        "Dock: toggle visibility",
        "bash -c 'case $(omarchy dock visibility) in hidden) omarchy dock visibility always ;; *) omarchy dock visibility hidden ;; esac'",
    ),
    (
        "J",
        "Dock: cycle position",
        'bash -c \'b=$(omarchy bar position 2>/dev/null); c=$(omarchy dock position); s=; for n in bottom left top right bottom left top right; do [ -n "$s" ] && [ "$n" != "$b" ] && { omarchy dock position "$n"; exit 0; }; [ "$n" = "$c" ] && s=1; done; omarchy dock position bottom\'',
    ),
)

REQUIRED_PLUGIN_FILES: tuple[str, ...] = (
    "manifest.json",
    "Panel.qml",
    "ui/CheatSheet.qml",
    "ui/ConfigureMenu.qml",
    "ui/KeyCombo.qml",
    "ui/KeyLegend.qml",
    "ui/HeldKeys.qml",
    "ui/HeldKeys.lua",
    "ui/SearchWords.json",
    "ui/ShortcutRow.qml",
    "lib/HyprctlLua.js",
    "lib/TabMemory.js",
    "lib/ShortcutTransforms.js",
    "lib/DisplayLabels.js",
    "lib/ColumnPages.js",
    "lib/WindowChrome.js",
    "lib/HelperResponse.js",
    "lib/ManualLinks.js",
    "lib/RuntimePaths.js",
    "lib/ViewportPaging.js",
    "lib/Search.js",
    "helper/shortcuts.py",
    "helper/agent_lookup.py",
    "helper/shortcut_extractor.py",
    "helper/lock_watcher.py",
    "scripts/cheatsheet-setup.py",
    "scripts/cheatsheet-herdr",
    "scripts/check-shortcuts.py",
    "skills/customizing-cheatsheet/SKILL.md",
    "service/qmldir",
    "service/ShortcutService.qml",
    "service/HelperRequest.qml",
)

VALID_AGENTS: frozenset[str] = frozenset(
    {
        "auto",
        "claude",
        "claude-code",
        "grok",
        "pi",
        "omp",
        "oh-my-pi",
        "qwen",
        "qwen-code",
    }
)

LUA_BIND_RE = re.compile(r"""\bo\.bind(?:_[A-Za-z0-9_]+)?\s*\(\s*(["'])([^"']+)\1""")
LUA_UNBIND_RE = re.compile(r"""\bhl\.unbind\s*\(\s*(["'])([^"']+)\1""")
SANITIZE_KEY_RE = re.compile(r"[^A-Za-z0-9._-]+")
MAX_EXTRACTED_SECTIONS = 8
MAX_EXTRACTED_SHORTCUTS = 60
MAX_ACTION_LENGTH = 60


@dataclass(frozen=True)
class LuaBinding:
    chord: str
    normalized: tuple[frozenset[str], str]
    source: Path
    line_no: int
    line: str


@dataclass(frozen=True)
class BindingConflict:
    chord: str
    existing: LuaBinding


@dataclass(frozen=True)
class CheckResult:
    status: str  # "OK", "WARN", "FAIL"
    label: str
    detail: str


@dataclass(frozen=True)
class DefaultPaths:
    config_home: Path
    data_home: Path
    state_home: Path

    @property
    def bindings_file(self) -> Path:
        return self.config_home / "hypr" / "bindings.lua"

    @property
    def data_dir(self) -> Path:
        return self.data_home / "omarchy-cheatsheet"

    @property
    def prefs_file(self) -> Path:
        return self.state_home / "omarchy" / "cheatsheet-prefs.json"

    @property
    def config_file(self) -> Path:
        return self.data_dir / "config.json"

    @property
    def shell_config(self) -> Path:
        return self.config_home / "omarchy" / "shell.json"

    @property
    def plugin_link(self) -> Path:
        return self.config_home / "omarchy" / "plugins" / "ntw.cheatsheet"


def default_paths() -> DefaultPaths:
    home = Path.home()
    config_env = os.environ.get("XDG_CONFIG_HOME", "").strip()
    data_env = os.environ.get("XDG_DATA_HOME", "").strip()
    state_env = os.environ.get("XDG_STATE_HOME", "").strip()
    return DefaultPaths(
        config_home=Path(config_env) if config_env else home / ".config",
        data_home=Path(data_env) if data_env else home / ".local" / "share",
        state_home=Path(state_env) if state_env else home / ".local" / "state",
    )


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            handle.write(text)
            tmp_path = Path(handle.name)
        tmp_path.replace(path)
    except BaseException:
        if tmp_path is not None:
            with contextlib.suppress(OSError):
                tmp_path.unlink()
        raise


def load_validator() -> Callable[[Path], list[str]]:
    spec = importlib.util.spec_from_file_location(
        "omarchy_check_shortcuts", CHECK_SHORTCUTS_SCRIPT
    )
    if spec is None or spec.loader is None:
        msg = f"Unable to load validator from {CHECK_SHORTCUTS_SCRIPT}"
        raise RuntimeError(msg)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    validate_fn = getattr(module, "validate_file", None)
    if not callable(validate_fn):
        msg = f"{CHECK_SHORTCUTS_SCRIPT} does not expose validate_file"
        raise RuntimeError(msg)
    return cast("Callable[[Path], list[str]]", validate_fn)


def sanitize_key(key: str) -> str:
    return SANITIZE_KEY_RE.sub("_", key)


# ---- Bindings helpers -------------------------------------------------------


def split_chord_tokens(chord: str) -> list[str]:
    return [part.strip() for part in chord.split("+") if part.strip()]


def normalize_chord(chord: str) -> tuple[frozenset[str], str]:
    tokens = split_chord_tokens(chord)
    if not tokens:
        return (frozenset(), "")
    mods: set[str] = set()
    for token in tokens[:-1]:
        upper = token.upper()
        mods.add(MODIFIER_ALIASES.get(upper, upper))
    key = tokens[-1].lower()
    return (frozenset(mods), key)


def combine_prefix_and_key(prefix: str, key_spec: str) -> str:
    prefix_tokens = split_chord_tokens(prefix)
    if not prefix_tokens:
        msg = "Prefix must contain at least one modifier"
        raise ValueError(msg)
    suffix_tokens = split_chord_tokens(key_spec)
    if not suffix_tokens:
        msg = "Key spec must not be empty"
        raise ValueError(msg)

    seen_mods: set[str] = set()
    ordered_mods: list[str] = []
    for token in [*prefix_tokens, *suffix_tokens[:-1]]:
        if not re.fullmatch(r"[A-Za-z0-9_]+", token):
            msg = f"Invalid modifier token in prefix: {token!r}"
            raise ValueError(msg)
        canonical = MODIFIER_ALIASES.get(token.upper(), token.upper())
        if canonical not in seen_mods:
            seen_mods.add(canonical)
            ordered_mods.append(canonical)
    return " + ".join([*ordered_mods, suffix_tokens[-1]])


def detect_keyboard_layout(config_home: Path | None = None) -> str:
    candidates: list[Path] = []
    if config_home is not None:
        candidates.append(config_home / "omarchy" / "keyboard-layouts")
    candidates.append(Path("/etc/vconsole.conf"))
    for path in candidates:
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for line in text.splitlines():
            match = re.match(r"^\s*XKBLAYOUT\s*=\s*['\"]?([A-Za-z0-9_-]+)", line)
            if match:
                primary = match.group(1).split(",")[0].lower()
                return "us" if primary in ANSI_LAYOUTS else "iso"
    return "us"


def resolve_layout_choice(choice: str, config_home: Path | None = None) -> str:
    if choice == "auto":
        return detect_keyboard_layout(config_home)
    return "iso" if choice == "iso" else "us"


def generate_bindings(
    prefix: str, *, include_dock: bool = False, layout: str = "us"
) -> list[tuple[str, str, str]]:
    specs = (*BINDING_SPECS, *DOCK_BINDING_SPECS) if include_dock else BINDING_SPECS
    result: list[tuple[str, str, str]] = []
    for key_spec, desc, cmd in specs:
        effective_key = (
            ISO_KEY_OVERRIDES.get(key_spec, key_spec) if layout == "iso" else key_spec
        )
        result.append((combine_prefix_and_key(prefix, effective_key), desc, cmd))
    return result


def _lua_quote(value: str) -> str:
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\r", "\\r")
        .replace("\n", "\\n")
    )
    return f'"{escaped}"'


def render_managed_block(
    prefix: str, *, include_dock: bool = False, layout: str = "us"
) -> str:
    entries = generate_bindings(prefix, include_dock=include_dock, layout=layout)
    safe_prefix = " + ".join(
        MODIFIER_ALIASES.get(t.upper(), t.upper()) for t in split_chord_tokens(prefix)
    )
    lines = [
        BLOCK_START,
        f"-- Managed by scripts/cheatsheet-setup.py (prefix: {safe_prefix}, layout: {layout})",
    ]
    lines.extend(
        f"o.bind({_lua_quote(chord)}, {_lua_quote(desc)}, {_lua_quote(cmd)})"
        for chord, desc, cmd in entries
    )
    lines.append(BLOCK_END)
    return "\n".join(lines)


def find_block_span(
    lines: Sequence[str], start_marker: str, end_marker: str
) -> tuple[int, int] | None:
    start_idx: int | None = None
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped == start_marker:
            start_idx = idx
        elif stripped == end_marker and start_idx is not None:
            return (start_idx, idx)
    return None


def find_managed_block_span(lines: Sequence[str]) -> tuple[int, int] | None:
    return find_block_span(lines, BLOCK_START, BLOCK_END)


def scan_lua_file(
    path: Path, *, skip_span: tuple[int, int] | None = None
) -> tuple[list[LuaBinding], set[tuple[frozenset[str], str]]]:
    bindings: list[LuaBinding] = []
    unbound: set[tuple[frozenset[str], str]] = set()
    if not path.is_file():
        return bindings, unbound

    lines = path.read_text(encoding="utf-8").splitlines()
    for idx, line in enumerate(lines):
        if skip_span is not None and skip_span[0] <= idx <= skip_span[1]:
            continue
        stripped = line.lstrip()
        if stripped.startswith("--"):
            continue
        for match in LUA_UNBIND_RE.finditer(line):
            unbound.add(normalize_chord(match.group(2)))
        for match in LUA_BIND_RE.finditer(line):
            chord = match.group(2)
            bindings.append(
                LuaBinding(
                    chord=chord,
                    normalized=normalize_chord(chord),
                    source=path,
                    line_no=idx + 1,
                    line=line.strip(),
                )
            )
    return bindings, unbound


def collect_default_bindings(
    default_bindings_dir: Path, unbound: set[tuple[frozenset[str], str]]
) -> list[LuaBinding]:
    if not default_bindings_dir.is_dir():
        return []
    result: list[LuaBinding] = []
    for lua_path in sorted(default_bindings_dir.glob("*.lua")):
        found, _ = scan_lua_file(lua_path)
        result.extend(b for b in found if b.normalized not in unbound)
    return result


def _strip_lua_comment(line: str) -> str:
    quote: str | None = None
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if quote is not None:
            if ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in ('"', "'"):
            quote = ch
        elif ch == "-" and idx + 1 < len(line) and line[idx + 1] == "-":
            return line[:idx]
    return line


def _is_cheatsheet_owned_binding(line: str, include_dock: bool = False) -> bool:
    code = _strip_lua_comment(line)
    if "ntw.cheatsheet" in code:
        return True
    return include_dock and (
        '"Dock: toggle visibility"' in code or '"Dock: cycle position"' in code
    )


def collect_existing_bindings(
    bindings_file: Path,
    default_bindings_dir: Path,
    *,
    ignore_owned: bool = False,
    include_dock: bool = False,
) -> list[LuaBinding]:
    user_lines = (
        bindings_file.read_text(encoding="utf-8").splitlines()
        if bindings_file.is_file()
        else []
    )
    span = find_managed_block_span(user_lines)
    user_bindings, unbound = scan_lua_file(bindings_file, skip_span=span)
    if ignore_owned:
        user_bindings = [
            b
            for b in user_bindings
            if not _is_cheatsheet_owned_binding(b.line, include_dock=include_dock)
        ]
    default_bindings = collect_default_bindings(default_bindings_dir, unbound)
    return [*user_bindings, *default_bindings]


def find_conflicts(
    chords: Sequence[str], existing: Sequence[LuaBinding]
) -> list[BindingConflict]:
    by_norm: dict[tuple[frozenset[str], str], list[LuaBinding]] = {}
    for entry in existing:
        by_norm.setdefault(entry.normalized, []).append(entry)

    conflicts: list[BindingConflict] = []
    for chord in chords:
        norm = normalize_chord(chord)
        conflicts.extend(
            BindingConflict(chord=chord, existing=match)
            for match in by_norm.get(norm, ())
        )
    return conflicts


def apply_block(
    existing_text: str, block: str, start_marker: str, end_marker: str
) -> str:
    lines = existing_text.splitlines()
    span = find_block_span(lines, start_marker, end_marker)
    block_lines = block.splitlines()
    if span is not None:
        updated = [*lines[: span[0]], *block_lines, *lines[span[1] + 1 :]]
    else:
        trimmed = list(lines)
        while trimmed and not trimmed[-1].strip():
            trimmed.pop()
        updated = [*trimmed, "", *block_lines] if trimmed else block_lines
    return "\n".join(updated) + "\n"


def apply_managed_block(existing_text: str, block: str) -> str:
    return apply_block(existing_text, block, BLOCK_START, BLOCK_END)


def remove_block(
    existing_text: str, start_marker: str, end_marker: str
) -> tuple[str, bool]:
    lines = existing_text.splitlines()
    span = find_block_span(lines, start_marker, end_marker)
    if span is None:
        return existing_text, False

    before = list(lines[: span[0]])
    after = list(lines[span[1] + 1 :])
    while before and not before[-1].strip():
        before.pop()
    while after and not after[0].strip():
        after.pop(0)

    merged = [*before, "", *after] if before and after else [*before, *after]
    return ("\n".join(merged) + "\n") if merged else "", True


def remove_managed_block(existing_text: str) -> tuple[str, bool]:
    return remove_block(existing_text, BLOCK_START, BLOCK_END)


def format_conflicts(conflicts: Sequence[BindingConflict]) -> str:
    lines = [f"Found {len(conflicts)} binding conflict(s):"]
    for conflict in conflicts:
        ex = conflict.existing
        lines.append(
            f"  {conflict.chord} conflicts with {ex.source}:{ex.line_no} ({ex.chord})"
        )
    return "\n".join(lines)


def _scan_managed_block(
    lines: Sequence[str], span: tuple[int, int], source: Path
) -> list[LuaBinding]:
    found: list[LuaBinding] = []
    for idx in range(span[0], span[1] + 1):
        if lines[idx].lstrip().startswith("--"):
            continue
        found.extend(
            LuaBinding(
                chord=match.group(2),
                normalized=normalize_chord(match.group(2)),
                source=source,
                line_no=idx + 1,
                line=lines[idx].strip(),
            )
            for match in LUA_BIND_RE.finditer(lines[idx])
        )
    return found


def render_keyboard_loader_block(keyboard_file: Path) -> str:
    resolved = keyboard_file.expanduser().resolve()
    escaped = (
        str(resolved)
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\r", "\\r")
        .replace("\n", "\\n")
    )
    return "\n".join(
        [
            BLOCK_START,
            CHEATSHEET_KEYBOARD_HEADER,
            f'pcall(dofile, "{escaped}")',
            BLOCK_END,
        ]
    )


def _extract_loader_target(lines: list[str], span: tuple[int, int]) -> Path | None:
    for line in lines[span[0] : span[1] + 1]:
        match = re.search(
            r"""(?:pcall\(\s*dofile\s*,\s*|dofile\(\s*)(['"])([^'"]+)\1\s*\)""",
            line,
        )
        if match:
            return Path(match.group(2)).expanduser()
    return None


def _keyboard_file_has_only_header(text: str) -> bool:
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped == CHEATSHEET_KEYBOARD_HEADER:
            continue
        return False
    return True


def check_bindings_state(
    bindings_file: Path, default_bindings_dir: Path
) -> tuple[bool, str, list[BindingConflict]]:
    if not bindings_file.is_file():
        return False, f"Bindings file not found: {bindings_file}", []

    lines = bindings_file.read_text(encoding="utf-8").splitlines()
    span = find_managed_block_span(lines)
    if span is not None:
        loader_target = _extract_loader_target(lines, span)
        if loader_target is not None:
            if not loader_target.is_file():
                return (
                    False,
                    f"Managed loader points to missing file: {loader_target}",
                    [],
                )
            kb_lines = loader_target.read_text(encoding="utf-8").splitlines()
            kb_span = find_managed_block_span(kb_lines)
            block_bindings = (
                _scan_managed_block(kb_lines, kb_span, loader_target)
                if kb_span is not None
                else []
            )
            if not block_bindings:
                return (
                    False,
                    f"Managed keyboard file {loader_target} contains no cheat sheet bindings",
                    [],
                )
            existing = collect_existing_bindings(bindings_file, default_bindings_dir)
            conflicts = find_conflicts([b.chord for b in block_bindings], existing)
            if conflicts:
                return False, format_conflicts(conflicts), conflicts
            return (
                True,
                f"Managed bindings present in {loader_target} ({len(block_bindings)} bindings, 0 conflicts)",
                [],
            )
        block_bindings = _scan_managed_block(lines, span, bindings_file)
        if not block_bindings:
            return False, "Managed block is present but contains no bindings", []
        existing = collect_existing_bindings(bindings_file, default_bindings_dir)
        conflicts = find_conflicts([b.chord for b in block_bindings], existing)
        if conflicts:
            return False, format_conflicts(conflicts), conflicts
        return (
            True,
            f"Managed block present ({len(block_bindings)} bindings, 0 conflicts)",
            [],
        )

    all_user, unbound = scan_lua_file(bindings_file)
    cheatsheet_user = [b for b in all_user if "ntw.cheatsheet" in b.line]
    if not cheatsheet_user:
        return False, f"No ntw.cheatsheet bindings found in {bindings_file}", []

    other_user = [b for b in all_user if "ntw.cheatsheet" not in b.line]
    default_bindings = collect_default_bindings(default_bindings_dir, unbound)
    conflicts = find_conflicts(
        [b.chord for b in cheatsheet_user], [*other_user, *default_bindings]
    )
    if conflicts:
        return False, format_conflicts(conflicts), conflicts
    return (
        True,
        f"Unmanaged ntw.cheatsheet bindings present ({len(cheatsheet_user)} bindings, 0 conflicts)",
        [],
    )


def _remove_bindings(bindings_file: Path) -> int:
    if not bindings_file.is_file():
        print(f"No bindings file at {bindings_file}; nothing to remove.")
        return 0
    current = bindings_file.read_text(encoding="utf-8")
    lines = current.splitlines()
    span = find_managed_block_span(lines)
    keyboard_file = (
        _extract_loader_target(lines, span)
        if span is not None
        else bindings_file.parent / CHEATSHEET_KEYBOARD_FILENAME
    )
    removed_any = False
    keep_loader = False
    if keyboard_file is not None and keyboard_file.is_file():
        kb_text = keyboard_file.read_text(encoding="utf-8")
        kb_updated, kb_removed = remove_managed_block(kb_text)
        if kb_removed:
            removed_any = True
            if _keyboard_file_has_only_header(kb_updated):
                keyboard_file.unlink()
            else:
                atomic_write_text(keyboard_file, kb_updated)
                keep_loader = True
    if not keep_loader:
        updated, removed = remove_managed_block(current)
        if removed:
            atomic_write_text(bindings_file, updated)
            removed_any = True
    if not removed_any:
        print(f"No managed ntw.cheatsheet block found in {bindings_file}.")
        return 0
    print(f"Removed managed ntw.cheatsheet bindings from {bindings_file}.")
    return 0


def _strip_unmanaged_owned_bindings(
    existing_text: str, *, include_dock: bool = False
) -> tuple[str, int]:
    lines = existing_text.splitlines()
    span = find_managed_block_span(lines)
    kept: list[str] = []
    removed = 0
    for idx, line in enumerate(lines):
        in_span = span is not None and span[0] <= idx <= span[1]
        if (
            not in_span
            and not line.lstrip().startswith("--")
            and LUA_BIND_RE.search(line)
            and _is_cheatsheet_owned_binding(line, include_dock=include_dock)
        ):
            removed += 1
            continue
        kept.append(line)
    if removed == 0:
        return existing_text, 0
    return ("\n".join(kept) + "\n") if kept else "", removed


def _apply_bindings(
    bindings_file: Path,
    block: str,
    chords: Sequence[str],
    conflicts: Sequence[BindingConflict],
    force: bool,
    *,
    include_dock: bool = False,
) -> int:
    if conflicts and not force:
        print(format_conflicts(conflicts), file=sys.stderr)
        print(
            "Refusing to write; re-run with --force or pick another --prefix.",
            file=sys.stderr,
        )
        return 1
    current = (
        bindings_file.read_text(encoding="utf-8") if bindings_file.is_file() else ""
    )
    cleaned, migrated = _strip_unmanaged_owned_bindings(
        current, include_dock=include_dock
    )
    keyboard_file = (bindings_file.parent / CHEATSHEET_KEYBOARD_FILENAME).resolve()
    kb_current = (
        keyboard_file.read_text(encoding="utf-8")
        if keyboard_file.is_file()
        else f"{CHEATSHEET_KEYBOARD_HEADER}\n"
    )
    kb_lines = kb_current.splitlines()
    if (
        find_managed_block_span(kb_lines) is None
        and find_block_span(
            kb_lines, REBINDS_OVERLAY_BLOCK_START, REBINDS_OVERLAY_BLOCK_END
        )
        is not None
    ):
        reb_span = find_block_span(
            kb_lines, REBINDS_OVERLAY_BLOCK_START, REBINDS_OVERLAY_BLOCK_END
        )
        assert reb_span is not None
        prefix = "\n".join(kb_lines[: reb_span[0]]).rstrip("\n")
        suffix = "\n".join(kb_lines[reb_span[0] :]).lstrip("\n")
        parts = [p for p in (prefix, block.strip("\n"), suffix) if p]
        updated_kb = "\n\n".join(parts) + "\n"
    else:
        updated_kb = apply_managed_block(kb_current, block)
    atomic_write_text(keyboard_file, updated_kb)
    loader_block = render_keyboard_loader_block(keyboard_file)
    cleaned_lines = cleaned.splitlines()
    rebinds_span = find_block_span(
        cleaned_lines, REBINDS_BLOCK_START, REBINDS_BLOCK_END
    )
    if rebinds_span is not None:
        rebinds_target = _extract_loader_target(cleaned_lines, rebinds_span)
        if rebinds_target is not None and rebinds_target.resolve() == keyboard_file:
            cleaned, _ = remove_block(cleaned, REBINDS_BLOCK_START, REBINDS_BLOCK_END)
    atomic_write_text(bindings_file, apply_managed_block(cleaned, loader_block))
    if migrated:
        print(
            f"Migrated {migrated} existing unmanaged ntw.cheatsheet binding(s) into {keyboard_file}."
        )
    print(
        f"Wrote {len(chords)} bindings to {keyboard_file} and registered loader in {bindings_file}."
    )
    if conflicts:
        print(format_conflicts(conflicts))
    return 0


def cmd_bindings(args: argparse.Namespace) -> int:
    paths = default_paths()
    bindings_file = (
        (Path(args.bindings_file) if args.bindings_file else paths.bindings_file)
        .expanduser()
        .resolve()
    )
    default_dir = (
        Path(args.default_bindings_dir)
        if args.default_bindings_dir
        else DEFAULT_OMARCHY_BINDINGS_DIR
    )

    if args.remove:
        return _remove_bindings(bindings_file)

    if args.check:
        ok, message, _ = check_bindings_state(bindings_file, default_dir)
        print(message)
        return 0 if ok else 1

    layout = resolve_layout_choice(args.layout, paths.config_home)
    try:
        block = render_managed_block(
            args.prefix, include_dock=args.include_dock, layout=layout
        )
        chords = [
            chord
            for chord, _, _ in generate_bindings(
                args.prefix, include_dock=args.include_dock, layout=layout
            )
        ]
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    existing = collect_existing_bindings(
        bindings_file,
        default_dir,
        ignore_owned=True,
        include_dock=args.include_dock,
    )
    conflicts = find_conflicts(chords, existing)

    if args.apply:
        return _apply_bindings(
            bindings_file,
            block,
            chords,
            conflicts,
            args.force,
            include_dock=args.include_dock,
        )

    print(block)
    print()
    if conflicts:
        print(format_conflicts(conflicts))
    else:
        print(f"No conflicts detected against {bindings_file} and {default_dir}.")
    return 0


REBINDS_OVERLAY_HEADER = "-- Managed by scripts/cheatsheet-setup.py rebinds"


def render_rebinds_hook(overlay_file: Path) -> str:
    resolved = overlay_file.expanduser().resolve()
    escaped = (
        str(resolved)
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\r", "\\r")
        .replace("\n", "\\n")
    )
    return "\n".join(
        [
            REBINDS_BLOCK_START,
            REBINDS_OVERLAY_HEADER,
            f'pcall(dofile, "{escaped}")',
            REBINDS_BLOCK_END,
        ]
    )


def _is_managed_rebinds_overlay(overlay_file: Path) -> bool:
    if overlay_file.is_symlink():
        return False
    try:
        text = overlay_file.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False
    stripped, removed = remove_block(
        text, REBINDS_OVERLAY_BLOCK_START, REBINDS_OVERLAY_BLOCK_END
    )
    if removed:
        stripped_no_bindings, _ = remove_block(stripped, BLOCK_START, BLOCK_END)
        return _keyboard_file_has_only_header(stripped_no_bindings)
    # Legacy unmanaged-block format: only treat as fully managed if the
    # remaining body matches one of the exact generated rebinds templates.
    stripped_no_bindings, _ = remove_block(text, BLOCK_START, BLOCK_END)
    normalized = "\n".join(
        line.rstrip() for line in stripped_no_bindings.strip().splitlines()
    )
    for layout in ("us", "iso"):
        for take_over in (False, True):
            candidate = "\n".join(
                line.rstrip()
                for line in render_recommended_rebinds(
                    layout=layout, take_over_super_k=take_over
                )
                .strip()
                .splitlines()
            )
            if normalized == candidate:
                return True
    return False


def _is_managed_keyboard_file(overlay_file: Path) -> bool:
    if _is_managed_rebinds_overlay(overlay_file):
        return True
    try:
        text = overlay_file.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False
    stripped, _ = remove_block(
        text, REBINDS_OVERLAY_BLOCK_START, REBINDS_OVERLAY_BLOCK_END
    )
    stripped, _ = remove_block(stripped, BLOCK_START, BLOCK_END)
    return _keyboard_file_has_only_header(stripped)


RECOMMENDED_REBINDS_UNBINDS: tuple[str, ...] = (
    "ALT + TAB",
    "ALT + SHIFT + TAB",
    "CTRL + ALT + TAB",
    "CTRL + ALT + SHIFT + TAB",
    "CTRL + ALT + DELETE",
)


def _recommended_rebind_entries(
    layout: str = "us", take_over_super_k: bool = False
) -> tuple[tuple[str, str], ...]:
    left_key = "SUPER + code:34" if layout == "iso" else "SUPER + bracketleft"
    right_key = "SUPER + code:35" if layout == "iso" else "SUPER + bracketright"
    entries: list[tuple[str, str]] = [
        (
            "SUPER + TAB",
            '_cs_bind("SUPER + TAB", "Next window in current workspace", _cs_cycle(true))',
        ),
        (
            "SUPER + SHIFT + TAB",
            '_cs_bind("SUPER + SHIFT + TAB", "Previous window in current workspace", _cs_cycle(false))',
        ),
        (
            "SUPER + Page_Up",
            '_cs_bind("SUPER + Page_Up", "Previous workspace", hl.dsp.focus({ workspace = "e-1" }))',
        ),
        (
            "SUPER + Page_Down",
            '_cs_bind("SUPER + Page_Down", "Next workspace", hl.dsp.focus({ workspace = "e+1" }))',
        ),
        (
            "SUPER + CTRL + Page_Up",
            '_cs_bind("SUPER + CTRL + Page_Up", "Previous monitor", hl.dsp.focus({ monitor = "-1" }))',
        ),
        (
            "SUPER + CTRL + Page_Down",
            '_cs_bind("SUPER + CTRL + Page_Down", "Next monitor", hl.dsp.focus({ monitor = "+1" }))',
        ),
        (
            "SUPER + ALT + DELETE",
            '_cs_bind("SUPER + ALT + DELETE", "Close all windows", "omarchy-hyprland-window-close-all")',
        ),
        (
            left_key,
            f'_cs_bind("{left_key}", "Move window earlier within group",\n'
            "  hl.dsp.group.move_window({ forward = false }))",
        ),
        (
            right_key,
            f'_cs_bind("{right_key}", "Move window later within group",\n'
            "  hl.dsp.group.move_window({ forward = true }))",
        ),
        (
            "SUPER + CTRL + SHIFT + LEFT",
            '_cs_bind("SUPER + CTRL + SHIFT + LEFT", "Resize window left by 20 pixels",\n'
            "  hl.dsp.window.resize({ x = -20, y = 0, relative = true }), { repeating = true })",
        ),
        (
            "SUPER + CTRL + SHIFT + RIGHT",
            '_cs_bind("SUPER + CTRL + SHIFT + RIGHT", "Resize window right by 20 pixels",\n'
            "  hl.dsp.window.resize({ x = 20, y = 0, relative = true }), { repeating = true })",
        ),
        (
            "SUPER + CTRL + SHIFT + UP",
            '_cs_bind("SUPER + CTRL + SHIFT + UP", "Resize window up by 20 pixels",\n'
            "  hl.dsp.window.resize({ x = 0, y = -20, relative = true }), { repeating = true })",
        ),
        (
            "SUPER + CTRL + SHIFT + DOWN",
            '_cs_bind("SUPER + CTRL + SHIFT + DOWN", "Resize window down by 20 pixels",\n'
            "  hl.dsp.window.resize({ x = 0, y = 20, relative = true }), { repeating = true })",
        ),
    ]
    if take_over_super_k:
        entries.extend(
            [
                (
                    "SUPER + K",
                    '_cs_bind("SUPER + K", "Cheat sheet", "omarchy-shell shell toggle ntw.cheatsheet \'{}\'")',
                ),
                (
                    "SUPER + CTRL + ALT + K",
                    '_cs_bind("SUPER + CTRL + ALT + K", "Keybindings", { menu = "learn.keybindings" })',
                ),
            ]
        )
    return tuple(entries)


def _extract_lua_quoted_chords(text: str) -> set[tuple[frozenset[str], str]]:
    found: set[tuple[frozenset[str], str]] = set()
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            continue
        code = stripped.split("--", 1)[0]
        for match in re.finditer(r"""(['"])([^'"\n]+)\1""", code):
            candidate = match.group(2).strip()
            if "+" not in candidate:
                continue
            mods, key = normalize_chord(candidate)
            if mods and key:
                found.add((mods, key))
    return found


def _inspect_rebinds_overlay(
    text: str, layout: str = "us", take_over_super_k: bool = False
) -> tuple[list[str], list[tuple[str, str]]]:
    present = _extract_lua_quoted_chords(text)
    missing_unbinds = [
        chord
        for chord in RECOMMENDED_REBINDS_UNBINDS
        if normalize_chord(chord) not in present
    ]
    missing_binds = [
        (chord, snippet)
        for chord, snippet in _recommended_rebind_entries(layout, take_over_super_k)
        if normalize_chord(chord) not in present
    ]
    return missing_unbinds, missing_binds


def _render_missing_rebinds_block(
    missing_unbinds: list[str], missing_binds: list[tuple[str, str]]
) -> str:
    lines: list[str] = [
        REBINDS_OVERLAY_BLOCK_START,
        REBINDS_OVERLAY_HEADER,
    ]
    if missing_binds:
        lines.extend(
            [
                "local function _cs_bind(keys, description, action, options)",
                "  hl.unbind(keys)",
                "  o.bind(keys, description, action, options)",
                "end",
            ]
        )
        if any("_cs_cycle(" in snippet for _, snippet in missing_binds):
            lines.extend(
                [
                    "local function _cs_cycle(next_window)",
                    "  return function()",
                    "    hl.dispatch(hl.dsp.window.cycle_next({ next = next_window }))",
                    "    hl.dispatch(hl.dsp.window.bring_to_top())",
                    "  end",
                    "end",
                ]
            )
    if missing_unbinds:
        quoted = ", ".join(f'"{chord}"' for chord in missing_unbinds)
        lines.extend(
            [
                f"for _, keys in ipairs({{ {quoted} }}) do",
                "  hl.unbind(keys)",
                "end",
            ]
        )
    for _, snippet in missing_binds:
        lines.append(snippet)
    lines.append(REBINDS_OVERLAY_BLOCK_END)
    return "\n".join(lines)


def _bindings_loads_overlay(bindings_text: str, overlay_file: Path, hook: str) -> bool:
    lines = bindings_text.splitlines()
    span = find_block_span(lines, REBINDS_BLOCK_START, REBINDS_BLOCK_END)
    if span is not None:
        expected_lines = [
            line
            for line in hook.splitlines()
            if line.startswith(("dofile(", "pcall(dofile,"))
        ]
        if expected_lines and expected_lines[0] in lines[span[0] : span[1] + 1]:
            return True
    resolved = str(overlay_file.expanduser().resolve())
    home = str(Path.home().resolve())
    rel_home = resolved[len(home) :] if resolved.startswith(home) else ""
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("--") or (
            "dofile(" not in stripped and "pcall(dofile," not in stripped
        ):
            continue
        if resolved in stripped:
            return True
        if rel_home and rel_home in stripped and 'os.getenv("HOME")' in stripped:
            return True
    return False


def render_recommended_rebinds(
    layout: str = "us", take_over_super_k: bool = False
) -> str:
    text = RECOMMENDED_REBINDS_LUA
    if layout == "iso":
        text = text.replace('"SUPER + bracketleft"', '"SUPER + code:34"').replace(
            '"SUPER + bracketright"', '"SUPER + code:35"'
        )
    if take_over_super_k:
        text = text.rstrip("\n") + "\n" + SUPER_K_TAKEOVER_LUA
    return text


def render_rebinds_overlay_block(
    layout: str = "us", take_over_super_k: bool = False
) -> str:
    body = render_recommended_rebinds(layout, take_over_super_k).rstrip("\n")
    return "\n".join(
        [
            REBINDS_OVERLAY_BLOCK_START,
            body,
            REBINDS_OVERLAY_BLOCK_END,
        ]
    )


def cmd_rebinds(args: argparse.Namespace) -> int:
    paths = default_paths()
    layout = resolve_layout_choice(args.layout, paths.config_home)
    bindings_file = (
        (Path(args.bindings_file) if args.bindings_file else paths.bindings_file)
        .expanduser()
        .resolve()
    )
    raw_overlay_file = (
        Path(args.overlay_file)
        if args.overlay_file
        else bindings_file.parent / CHEATSHEET_KEYBOARD_FILENAME
    ).expanduser()
    overlay_is_symlink = raw_overlay_file.is_symlink()
    overlay_file = raw_overlay_file.resolve()
    if overlay_file == bindings_file:
        print(
            f"Refusing to use the same path for overlay and bindings file: {overlay_file}",
            file=sys.stderr,
        )
        return 2
    take_over_super_k = bool(getattr(args, "take_over_super_k", False))
    hook = render_rebinds_hook(overlay_file)
    overlay_text = render_recommended_rebinds(layout, take_over_super_k)

    if args.remove:
        changed = False
        bindings_text: str | None = None
        if bindings_file.is_file():
            try:
                bindings_text = bindings_file.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                print(
                    f"Refusing to modify non-UTF-8 bindings file: {bindings_file}",
                    file=sys.stderr,
                )
                return 1
            updated, removed = remove_block(
                bindings_text, REBINDS_BLOCK_START, REBINDS_BLOCK_END
            )
            if removed:
                atomic_write_text(bindings_file, updated)
                bindings_text = updated
                changed = True
        unlinked_overlay = False
        if overlay_file.is_file():
            try:
                existing_overlay = overlay_file.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                existing_overlay = ""
            has_bindings_block = (
                find_managed_block_span(existing_overlay.splitlines()) is not None
            )
            if (
                not overlay_is_symlink
                and _is_managed_rebinds_overlay(overlay_file)
                and not has_bindings_block
            ):
                overlay_file.unlink()
                unlinked_overlay = True
                changed = True
            else:
                stripped, removed_overlay_block = remove_block(
                    existing_overlay,
                    REBINDS_OVERLAY_BLOCK_START,
                    REBINDS_OVERLAY_BLOCK_END,
                )
                if removed_overlay_block:
                    if not overlay_is_symlink and _keyboard_file_has_only_header(
                        stripped
                    ):
                        overlay_file.unlink()
                        unlinked_overlay = True
                    else:
                        atomic_write_text(overlay_file, stripped)
                        if not has_bindings_block:
                            print(
                                f"Preserved unmanaged overlay file (missing managed header): {overlay_file}"
                            )
                    changed = True
                elif not has_bindings_block:
                    print(
                        f"Preserved unmanaged overlay file (missing managed header): {overlay_file}"
                    )
        if unlinked_overlay and bindings_text is not None:
            b_lines = bindings_text.splitlines()
            b_span = find_managed_block_span(b_lines)
            if b_span is not None:
                loader_target = _extract_loader_target(b_lines, b_span)
                if (
                    loader_target is not None
                    and loader_target.resolve() == overlay_file
                ):
                    updated, removed = remove_managed_block(bindings_text)
                    if removed:
                        atomic_write_text(bindings_file, updated)
                        changed = True
        print(
            f"Removed recommended rebinds overlay ({overlay_file})."
            if changed
            else "No recommended rebinds overlay installed."
        )
        return 0

    if args.check:
        has_overlay = False
        if overlay_file.is_file():
            existing_overlay = overlay_file.read_text(encoding="utf-8", errors="ignore")
            if _is_managed_rebinds_overlay(overlay_file):
                if take_over_super_k:
                    has_overlay = (
                        'bind("SUPER + K", "Cheat sheet"' in existing_overlay
                        and 'menu = "learn.keybindings"' in existing_overlay
                    )
                else:
                    has_overlay = True
            else:
                missing_u, missing_b = _inspect_rebinds_overlay(
                    existing_overlay, layout, take_over_super_k
                )
                has_overlay = (
                    bool(existing_overlay.strip()) and not missing_u and not missing_b
                )
        has_hook = False
        if bindings_file.is_file():
            has_hook = _bindings_loads_overlay(
                bindings_file.read_text(encoding="utf-8", errors="ignore"),
                overlay_file,
                hook,
            )
        if has_overlay and has_hook:
            print(f"Recommended rebinds active ({overlay_file}).")
            return 0
        print(
            f"Recommended rebinds not active (overlay={has_overlay}, hook={has_hook})."
        )
        return 1

    if args.apply:
        if bindings_file.is_file():
            try:
                current = bindings_file.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                print(
                    f"Refusing to modify non-UTF-8 bindings file: {bindings_file}",
                    file=sys.stderr,
                )
                return 1
        else:
            current = ""
        if not args.overlay_file and not args.force:
            legacy_shared = (bindings_file.parent / "shared-keyboard.lua").resolve()
            if legacy_shared.is_file() and _bindings_loads_overlay(
                current, legacy_shared, render_rebinds_hook(legacy_shared)
            ):
                shared_text = legacy_shared.read_text(encoding="utf-8", errors="ignore")
                sh_u, sh_b = _inspect_rebinds_overlay(
                    shared_text, layout, take_over_super_k
                )
                existing_has_rebinds = (
                    overlay_file.is_file()
                    and REBINDS_BLOCK_START
                    in overlay_file.read_text(encoding="utf-8", errors="ignore")
                )
                if not sh_u and not sh_b and not existing_has_rebinds:
                    print(
                        f"All recommended layered chord rebinds are already active via {legacy_shared} "
                        f"(no changes needed)."
                    )
                    return 0
        if (
            overlay_file.is_file()
            and not _is_managed_keyboard_file(overlay_file)
            and not args.force
        ):
            try:
                existing_overlay = overlay_file.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                print(
                    f"Refusing to modify non-UTF-8 overlay file: {overlay_file}",
                    file=sys.stderr,
                )
                return 1
            base_overlay, _ = remove_block(
                existing_overlay,
                REBINDS_OVERLAY_BLOCK_START,
                REBINDS_OVERLAY_BLOCK_END,
            )
            missing_unbinds, missing_binds = _inspect_rebinds_overlay(
                base_overlay, layout, take_over_super_k
            )
            already_loaded = _bindings_loads_overlay(current, overlay_file, hook)
            if not missing_unbinds and not missing_binds:
                if not already_loaded:
                    atomic_write_text(
                        bindings_file,
                        apply_block(
                            current, hook, REBINDS_BLOCK_START, REBINDS_BLOCK_END
                        ),
                    )
                    print(
                        f"All recommended layered chord rebinds are already present in {overlay_file} "
                        f"(preserved existing file and registered loader in {bindings_file})."
                    )
                else:
                    print(
                        f"All recommended layered chord rebinds are already present in {overlay_file} "
                        f"and loaded by {bindings_file} (no changes needed)."
                    )
                return 0
            extra_block = _render_missing_rebinds_block(missing_unbinds, missing_binds)
            atomic_write_text(
                overlay_file,
                apply_block(
                    base_overlay,
                    extra_block,
                    REBINDS_OVERLAY_BLOCK_START,
                    REBINDS_OVERLAY_BLOCK_END,
                ),
            )
            if not already_loaded:
                atomic_write_text(
                    bindings_file,
                    apply_block(current, hook, REBINDS_BLOCK_START, REBINDS_BLOCK_END),
                )
            print(
                f"Preserved existing {overlay_file} and added {len(missing_unbinds)} missing unbind(s) "
                f"and {len(missing_binds)} missing binding(s)."
            )
            return 0
        wrapped_overlay = render_rebinds_overlay_block(layout, take_over_super_k)
        if overlay_file.is_file():
            try:
                existing_overlay = overlay_file.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                existing_overlay = ""
            if find_managed_block_span(existing_overlay.splitlines()) is not None:
                atomic_write_text(
                    overlay_file,
                    apply_block(
                        existing_overlay,
                        wrapped_overlay,
                        REBINDS_OVERLAY_BLOCK_START,
                        REBINDS_OVERLAY_BLOCK_END,
                    ),
                )
            else:
                atomic_write_text(overlay_file, wrapped_overlay + "\n")
        else:
            atomic_write_text(overlay_file, wrapped_overlay + "\n")
        if not _bindings_loads_overlay(current, overlay_file, hook):
            atomic_write_text(
                bindings_file,
                apply_block(current, hook, REBINDS_BLOCK_START, REBINDS_BLOCK_END),
            )
        print(f"Wrote {overlay_file} and registered loader in {bindings_file}.")
        return 0

    print(f"-- Overlay file: {overlay_file}")
    print(overlay_text.rstrip())
    print()
    print(f"-- Loader block for {bindings_file}:")
    print(hook)
    return 0


# ---- Omarchy Herdr launcher helpers -----------------------------------------


def _has_managed_marker(path: Path, marker: str = HERDR_MANAGED_MARKER) -> bool:
    try:
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()[:3]
    except OSError:
        return False
    return any(line.strip() == marker for line in lines)


def _is_managed_herdr_symlink(link_path: Path) -> bool:
    if not link_path.is_symlink():
        return False
    try:
        return link_path.resolve() == HERDR_LAUNCHER_SOURCE.resolve()
    except OSError:
        return False


def render_herdr_terminal_wrapper(launcher_link: Path) -> str:
    quoted_launcher = shlex.quote(str(launcher_link))
    inner_cmd = f"omarchy-launch-terminal --app-id=org.omarchy.herdr {quoted_launcher}"
    return "\n".join(
        [
            "#!/bin/bash",
            HERDR_MANAGED_MARKER,
            "# Managed by omarchy-cheatsheet (scripts/cheatsheet-setup.py herdr --apply).",
            "# Restore stock Omarchy Herdr with: scripts/cheatsheet-setup.py herdr --restore",
            f"exec omarchy-launch-or-focus org.omarchy.herdr {shlex.quote(inner_cmd)}",
            "",
        ]
    )


def render_herdr_desktop_entry(terminal_wrapper: Path) -> str:
    return "\n".join(
        [
            HERDR_MANAGED_MARKER,
            "[Desktop Entry]",
            "Version=1.0",
            "Name=Herdr",
            "Comment=Open or reattach to your persistent terminal workspace",
            f"Exec={terminal_wrapper}",
            "Icon=herdr",
            "X-Omarchy-Titlebar-Icon=herdr-app",
            "Terminal=false",
            "Type=Application",
            "StartupWMClass=org.omarchy.herdr",
            "Categories=System;",
            "",
        ]
    )


def render_herdr_bindings_block(terminal_wrapper: Path) -> str:
    escaped = str(terminal_wrapper).replace("\\", "\\\\").replace('"', '\\"')
    return "\n".join(
        [
            HERDR_BLOCK_START,
            'hl.unbind("SUPER + CTRL + RETURN")',
            f'o.bind("SUPER + CTRL + RETURN", "Herdr", "{escaped}")',
            HERDR_BLOCK_END,
        ]
    )


def cmd_herdr(args: argparse.Namespace) -> int:
    paths = default_paths()
    bindings_file = (
        (Path(args.bindings_file) if args.bindings_file else paths.bindings_file)
        .expanduser()
        .resolve()
    )
    bin_dir = (
        (Path(args.bin_dir) if args.bin_dir else Path.home() / ".local" / "bin")
        .expanduser()
        .resolve()
    )
    applications_dir = (
        (
            Path(args.applications_dir)
            if args.applications_dir
            else paths.data_home / "applications"
        )
        .expanduser()
        .resolve()
    )
    launcher_link = bin_dir / "cheatsheet-herdr"
    terminal_wrapper = bin_dir / "cheatsheet-herdr-terminal"
    desktop_file = applications_dir / "Herdr.desktop"

    wrapper_text = render_herdr_terminal_wrapper(launcher_link)
    desktop_text = render_herdr_desktop_entry(terminal_wrapper)
    bindings_block = render_herdr_bindings_block(terminal_wrapper)

    if args.restore:
        changed = False
        if bindings_file.is_file():
            try:
                current = bindings_file.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                print(
                    f"Refusing to modify non-UTF-8 bindings file: {bindings_file}",
                    file=sys.stderr,
                )
                return 1
            updated, removed = remove_block(current, HERDR_BLOCK_START, HERDR_BLOCK_END)
            if removed:
                atomic_write_text(bindings_file, updated)
                changed = True
        for managed_file in (desktop_file, terminal_wrapper):
            if managed_file.is_file() or managed_file.is_symlink():
                if _has_managed_marker(managed_file):
                    managed_file.unlink()
                    changed = True
                else:
                    print(
                        f"Preserved unmanaged file (missing managed header): {managed_file}"
                    )
        if launcher_link.exists() or launcher_link.is_symlink():
            if _is_managed_herdr_symlink(launcher_link):
                launcher_link.unlink()
                changed = True
            else:
                print(f"Preserved unmanaged launcher: {launcher_link}")
        if changed:
            print(
                "Restored stock Omarchy Herdr launcher and SUPER + CTRL + RETURN binding."
            )
            print("Reload Hyprland (`hyprctl reload`) and open a fresh Herdr window.")
        else:
            print("Stock Omarchy Herdr launcher is already active.")
        return 0

    if args.check:
        has_launcher = _is_managed_herdr_symlink(launcher_link)
        has_wrapper = (
            terminal_wrapper.is_file()
            and _has_managed_marker(terminal_wrapper)
            and os.access(terminal_wrapper, os.X_OK)
        )
        has_desktop = desktop_file.is_file() and _has_managed_marker(desktop_file)
        has_binding = False
        if bindings_file.is_file():
            lines = bindings_file.read_text(
                encoding="utf-8", errors="ignore"
            ).splitlines()
            span = find_block_span(lines, HERDR_BLOCK_START, HERDR_BLOCK_END)
            if span is not None:
                expected_bind = [
                    line
                    for line in bindings_block.splitlines()
                    if line.startswith("o.bind(")
                ]
                has_binding = bool(expected_bind) and (
                    expected_bind[0] in lines[span[0] : span[1] + 1]
                )
        if has_launcher and has_wrapper and has_desktop and has_binding:
            print(f"Cheatsheet per-window Herdr launcher active ({terminal_wrapper}).")
            return 0
        print(
            "Cheatsheet Herdr launcher not active "
            f"(launcher={has_launcher}, wrapper={has_wrapper}, "
            f"desktop={has_desktop}, binding={has_binding})."
        )
        return 1

    if args.apply:
        if not HERDR_LAUNCHER_SOURCE.is_file():
            print(
                f"Missing bundled launcher script: {HERDR_LAUNCHER_SOURCE}",
                file=sys.stderr,
            )
            return 1
        if (
            (launcher_link.exists() or launcher_link.is_symlink())
            and not _is_managed_herdr_symlink(launcher_link)
            and not args.force
        ):
            print(
                f"Refusing to overwrite unmanaged launcher: {launcher_link} (pass --force to overwrite).",
                file=sys.stderr,
            )
            return 1
        for target in (terminal_wrapper, desktop_file):
            if (
                (target.exists() or target.is_symlink())
                and not _has_managed_marker(target)
                and not args.force
            ):
                print(
                    f"Refusing to overwrite unmanaged file: {target} (pass --force to overwrite).",
                    file=sys.stderr,
                )
                return 1
        if bindings_file.is_file():
            try:
                current = bindings_file.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                print(
                    f"Refusing to modify non-UTF-8 bindings file: {bindings_file}",
                    file=sys.stderr,
                )
                return 1
        else:
            current = ""
        bin_dir.mkdir(parents=True, exist_ok=True)
        if launcher_link.exists() or launcher_link.is_symlink():
            launcher_link.unlink()
        launcher_link.symlink_to(HERDR_LAUNCHER_SOURCE)
        atomic_write_text(terminal_wrapper, wrapper_text)
        terminal_wrapper.chmod(0o755)
        atomic_write_text(desktop_file, desktop_text)
        atomic_write_text(
            bindings_file,
            apply_block(current, bindings_block, HERDR_BLOCK_START, HERDR_BLOCK_END),
        )
        print(f"Installed {launcher_link} -> {HERDR_LAUNCHER_SOURCE}")
        print(f"Wrote {terminal_wrapper} and {desktop_file}")
        print(f"Updated SUPER + CTRL + RETURN in {bindings_file}")
        print(
            "Reload Hyprland (`hyprctl reload`) and open a new Herdr window to use per-window tracking."
        )
        return 0

    print(f"# Symlink: {launcher_link} -> {HERDR_LAUNCHER_SOURCE}")
    print()
    print(f"# Wrapper script: {terminal_wrapper}")
    print(wrapper_text.rstrip())
    print()
    print(f"# Desktop entry override: {desktop_file}")
    print(desktop_text.rstrip())
    print()
    print(f"-- Hyprland binding block for {bindings_file}:")
    print(bindings_block)
    return 0


# ---- Override helpers -------------------------------------------------------


def resolve_library_entry(key: str, library_dir: Path) -> Path | None:
    candidates: list[Path] = []
    if key.endswith(".json"):
        candidates.append(library_dir / Path(key).name)
    sanitized = sanitize_key(key)
    candidates.append(library_dir / f"{sanitized}.json")
    if ":" not in key:
        candidates.extend(
            library_dir / f"{prefix}{sanitized}.json"
            for prefix in ("app_", "tui_", "web_", "shell_")
        )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def canonical_key_for(raw_key: str, library_entry: Path | None) -> str:
    if library_entry is not None:
        try:
            loaded: object = json.loads(library_entry.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            loaded = None
        if isinstance(loaded, dict):
            key_val = cast("dict[str, object]", loaded).get("key")
            if isinstance(key_val, str) and key_val.strip():
                return key_val.strip()
    cleaned = raw_key.removesuffix(".json")
    if ":" in cleaned:
        return cleaned
    for prefix in ("app_", "tui_", "web_", "shell_"):
        if cleaned.startswith(prefix):
            return f"{prefix[:-1]}:{cleaned[len(prefix) :]}"
    return f"app:{cleaned}"


def _parse_evidence_row(item: object) -> tuple[str, str, str] | None:
    if not isinstance(item, dict):
        return None
    entry = cast("dict[str, object]", item)
    keys_val = entry.get("keys")
    action_val = entry.get("action")
    kind_val = entry.get("kind")
    if not isinstance(keys_val, str) or not isinstance(action_val, str):
        return None
    keys_s = keys_val.strip()
    action_s = action_val.strip()[:MAX_ACTION_LENGTH]
    if not keys_s or not action_s:
        return None
    title = (
        kind_val.strip().replace("_", " ").title()
        if isinstance(kind_val, str) and kind_val.strip()
        else "Extracted"
    )
    return title, keys_s, action_s


def build_doc_from_evidence(key: str, evidence: dict[str, object]) -> dict[str, object]:
    raw_name = evidence.get("command") or key.split(":", 1)[-1]
    name = str(raw_name).strip() or key
    if name.islower():
        name = name.replace("-", " ").replace("_", " ").title()

    raw_bindings = evidence.get("bindings")
    items = cast("list[object]", raw_bindings) if isinstance(raw_bindings, list) else []
    grouped: dict[str, list[dict[str, str]]] = {}
    seen: set[tuple[str, str]] = set()
    total = 0

    for item in items:
        if total >= MAX_EXTRACTED_SHORTCUTS:
            break
        parsed = _parse_evidence_row(item)
        if parsed is None:
            continue
        title, keys_s, action_s = parsed
        pair = (keys_s, action_s)
        if pair in seen or (
            title not in grouped and len(grouped) >= MAX_EXTRACTED_SECTIONS
        ):
            continue
        seen.add(pair)
        grouped.setdefault(title, []).append({"keys": keys_s, "action": action_s})
        total += 1

    sections = [
        {"title": title, "shortcuts": rows} for title, rows in grouped.items() if rows
    ]
    return {"key": key, "name": name, "sections": sections}


def run_extractor(key: str) -> dict[str, object]:
    proc = subprocess.run(
        [sys.executable, "-B", str(EXTRACTOR_SCRIPT), key, "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        msg = (
            proc.stderr.strip()
            or f"shortcut_extractor.py exited with {proc.returncode}"
        )
        raise RuntimeError(msg)
    raw: object = json.loads(proc.stdout)
    if not isinstance(raw, dict):
        msg = "Unexpected non-object output from shortcut_extractor.py"
        raise RuntimeError(msg)
    return cast("dict[str, object]", raw)


def validate_doc_via_temp(
    doc: dict[str, object], filename: str, validate_file: Callable[[Path], list[str]]
) -> list[str]:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir) / filename
        tmp_path.write_text(
            json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        return validate_file(tmp_path)


def mark_override_checked(
    dest: Path, note: str, validate_file: Callable[[Path], list[str]]
) -> list[str]:
    try:
        raw: object = json.loads(dest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"{dest}: unable to parse JSON: {exc}"]
    if not isinstance(raw, dict):
        return [f"{dest}: root value must be a JSON object"]

    updated = dict(cast("dict[str, object]", raw))
    updated["source"] = "user"
    updated["checked"] = note
    findings = validate_doc_via_temp(updated, dest.name, validate_file)
    if findings:
        return findings

    atomic_write_text(dest, json.dumps(updated, indent=2, ensure_ascii=False) + "\n")
    return []


def cmd_override(args: argparse.Namespace) -> int:
    paths = default_paths()
    data_dir = Path(args.data_dir) if args.data_dir else paths.data_dir
    shortcuts_dir = data_dir / "shortcuts"
    validate_file = load_validator()

    library_entry = resolve_library_entry(args.key, LIBRARY_DIR)
    key = canonical_key_for(args.key, library_entry)
    dest = shortcuts_dir / f"{sanitize_key(key)}.json"

    if dest.exists() and args.extract and not args.force:
        print(
            f"error: override already exists at {dest} (re-run with --force to overwrite)",
            file=sys.stderr,
        )
        return 1

    should_scaffold = args.extract or args.force or not dest.exists()
    if should_scaffold:
        if not args.extract and library_entry is not None:
            text = library_entry.read_text(encoding="utf-8")
            atomic_write_text(dest, text)
            print(f"Copied {library_entry} -> {dest}")
        else:
            try:
                evidence = run_extractor(key)
            except (OSError, RuntimeError, json.JSONDecodeError) as exc:
                print(f"error: extraction failed: {exc}", file=sys.stderr)
                return 1
            doc = build_doc_from_evidence(key, evidence)
            rendered = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
            # Validate candidate before replacing any existing user override.
            shortcuts_dir.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                prefix=f".{dest.stem}-",
                suffix=".json",
                dir=shortcuts_dir,
                delete=False,
            ) as tmp:
                tmp.write(rendered)
                tmp_path = Path(tmp.name)
            try:
                candidate_findings = validate_file(tmp_path)
                if candidate_findings:
                    for finding in candidate_findings:
                        print(finding, file=sys.stderr)
                    return 1
                tmp_path.replace(dest)
            finally:
                tmp_path.unlink(missing_ok=True)
            print(f"Extracted {key} -> {dest}")
    else:
        print(f"Using existing override: {dest}")

    if args.mark_checked is not None:
        note = args.mark_checked.strip() or date.today().isoformat()
        findings = mark_override_checked(dest, note, validate_file)
        if findings:
            for finding in findings:
                print(finding, file=sys.stderr)
            return 1
        print(f"Validated and marked {dest} as user-checked ({note}).")
        return 0

    findings = validate_file(dest)
    if findings:
        for finding in findings:
            print(finding, file=sys.stderr)
        return 1
    print(f"Validated {dest} (OK).")
    return 0


# ---- Prefs helpers ----------------------------------------------------------


def parse_bool_flag(raw: str) -> bool:
    lowered = raw.strip().lower()
    if lowered in {"true", "1", "yes", "on"}:
        return True
    if lowered in {"false", "0", "no", "off"}:
        return False
    msg = f"Expected true or false, got {raw!r}"
    raise argparse.ArgumentTypeError(msg)


def read_json_object(path: Path) -> tuple[dict[str, object], str | None]:
    if not path.is_file():
        return {}, None
    try:
        loaded: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {}, str(exc)
    if not isinstance(loaded, dict):
        return {}, "root value must be a JSON object"
    return dict(cast("dict[str, object]", loaded)), None


def cmd_prefs(args: argparse.Namespace) -> int:
    paths = default_paths()
    prefs_file = Path(args.prefs_file) if args.prefs_file else paths.prefs_file
    config_file = Path(args.config_file) if args.config_file else paths.config_file

    prefs, prefs_err = read_json_object(prefs_file)
    if prefs_err is not None:
        print(f"error: {prefs_file}: {prefs_err}", file=sys.stderr)
        return 1

    config, config_err = read_json_object(config_file)
    if config_err is not None:
        print(f"error: {config_file}: {config_err}", file=sys.stderr)
        return 1

    prefs_changed = False
    if args.rail_width is not None:
        if args.rail_width < 0:
            print("error: --rail-width must be >= 0", file=sys.stderr)
            return 2
        prefs["railWidth"] = args.rail_width if args.rail_width > 0 else None
        prefs_changed = True
    if args.horizontal_height is not None:
        if args.horizontal_height < 0:
            print("error: --horizontal-height must be >= 0", file=sys.stderr)
            return 2
        prefs["horizontalHeight"] = (
            args.horizontal_height if args.horizontal_height > 0 else None
        )
        prefs_changed = True
    if args.keep_tab is not None:
        prefs["keepSelectedTab"] = args.keep_tab
        prefs_changed = True
    if args.hide_xf86 is not None:
        prefs["hideXf86Keys"] = args.hide_xf86
        prefs_changed = True

    if prefs_changed:
        prefs.setdefault("railWidth", None)
        prefs.setdefault("horizontalHeight", None)
        prefs.setdefault("keepSelectedTab", True)
        prefs.setdefault("hideXf86Keys", False)
        atomic_write_text(
            prefs_file, json.dumps(prefs, indent=2, ensure_ascii=False) + "\n"
        )

    if args.agent is not None:
        agent_name = args.agent.strip().lower()
        if agent_name not in VALID_AGENTS:
            print(
                f"error: unknown agent {args.agent!r}; valid: {', '.join(sorted(VALID_AGENTS))}",
                file=sys.stderr,
            )
            return 2
        config["agent"] = agent_name
        atomic_write_text(
            config_file, json.dumps(config, indent=2, ensure_ascii=False) + "\n"
        )

    effective_prefs = {
        "railWidth": prefs.get("railWidth"),
        "horizontalHeight": prefs.get("horizontalHeight"),
        "keepSelectedTab": prefs.get("keepSelectedTab", True),
        "hideXf86Keys": prefs.get("hideXf86Keys", False),
    }
    effective_agent = config.get("agent", "auto")
    print(f"Prefs ({prefs_file}):")
    print(f"  railWidth: {effective_prefs['railWidth']}")
    print(f"  horizontalHeight: {effective_prefs['horizontalHeight']}")
    print(f"  keepSelectedTab: {effective_prefs['keepSelectedTab']}")
    print(f"  hideXf86Keys: {effective_prefs['hideXf86Keys']}")
    print(f"Config ({config_file}):")
    print(f"  agent: {effective_agent}")
    return 0


# ---- Doctor helpers ---------------------------------------------------------


def check_plugin_files(
    repo_root: Path, plugin_link: Path, shell_config: Path
) -> list[CheckResult]:
    results: list[CheckResult] = []
    missing = [f for f in REQUIRED_PLUGIN_FILES if not (repo_root / f).is_file()]
    if missing:
        results.append(
            CheckResult("FAIL", "Plugin files", f"Missing: {', '.join(missing)}")
        )
    else:
        results.append(
            CheckResult(
                "OK",
                "Plugin files",
                f"All {len(REQUIRED_PLUGIN_FILES)} required files present in {repo_root}",
            )
        )

    if plugin_link.is_symlink() and plugin_link.resolve() == repo_root.resolve():
        results.append(
            CheckResult("OK", "Plugin link", f"{plugin_link} -> {repo_root}")
        )
    elif plugin_link.is_dir() and plugin_link.resolve() == repo_root.resolve():
        results.append(
            CheckResult("OK", "Plugin install", f"Installed directly at {plugin_link}")
        )
    else:
        results.append(
            CheckResult(
                "WARN",
                "Plugin link",
                f"{plugin_link} is not linked to {repo_root} (run ./install.sh)",
            )
        )

    if shell_config.is_file():
        shell_obj, err = read_json_object(shell_config)
        plugins = shell_obj.get("plugins") if err is None else None
        registered = False
        if isinstance(plugins, list):
            for entry in cast("list[object]", plugins):
                if entry == "ntw.cheatsheet" or (
                    isinstance(entry, dict)
                    and cast("dict[str, object]", entry).get("id") == "ntw.cheatsheet"
                ):
                    registered = True
                    break
        if err is not None:
            results.append(
                CheckResult("FAIL", "Shell config", f"{shell_config}: {err}")
            )
        elif registered:
            results.append(
                CheckResult(
                    "OK", "Shell config", f"ntw.cheatsheet registered in {shell_config}"
                )
            )
        else:
            results.append(
                CheckResult(
                    "WARN",
                    "Shell config",
                    f"ntw.cheatsheet not registered in {shell_config}",
                )
            )
    else:
        results.append(
            CheckResult("WARN", "Shell config", f"Not found: {shell_config}")
        )
    return results


def check_library_dir(library_dir: Path) -> CheckResult:
    if not library_dir.is_dir():
        return CheckResult("FAIL", "Library", f"Missing directory: {library_dir}")
    count = sum(1 for p in library_dir.glob("*.json") if p.is_file())
    if count == 0:
        return CheckResult("FAIL", "Library", f"No JSON files in {library_dir}")
    return CheckResult(
        "OK", "Library", f"{count} bundled shortcut files in {library_dir}"
    )


def check_prefs_file(prefs_file: Path) -> CheckResult:
    if not prefs_file.is_file():
        return CheckResult("OK", "Prefs", f"Using defaults ({prefs_file} not set)")
    prefs, err = read_json_object(prefs_file)
    if err is not None:
        return CheckResult("FAIL", "Prefs", f"{prefs_file}: {err}")
    bad = [
        f"{key}={prefs.get(key)!r}"
        for key in ("railWidth", "horizontalHeight")
        if prefs.get(key) is not None
        and (
            isinstance(prefs.get(key), bool)
            or not isinstance(prefs.get(key), int)
            or cast("int", prefs.get(key)) < 0
        )
    ]
    for key in ("keepSelectedTab", "hideXf86Keys"):
        val = prefs.get(key)
        if val is not None and not isinstance(val, bool):
            bad.append(f"{key}={val!r}")
    if bad:
        return CheckResult(
            "FAIL", "Prefs", f"Invalid field(s) in {prefs_file}: {', '.join(bad)}"
        )
    return CheckResult("OK", "Prefs", f"Valid ({prefs_file})")


def check_config_file(config_file: Path) -> CheckResult:
    if not config_file.is_file():
        return CheckResult("OK", "Config", f"Using defaults ({config_file} not set)")
    config, err = read_json_object(config_file)
    if err is not None:
        return CheckResult("FAIL", "Config", f"{config_file}: {err}")
    agent = config.get("agent")
    if agent is not None and (not isinstance(agent, str) or not agent.strip()):
        return CheckResult(
            "FAIL", "Config", f"Invalid agent in {config_file}: {agent!r}"
        )
    return CheckResult(
        "OK", "Config", f"Valid ({config_file}, agent={agent or 'auto'})"
    )


def check_prefs_and_config(prefs_file: Path, config_file: Path) -> list[CheckResult]:
    return [check_prefs_file(prefs_file), check_config_file(config_file)]


CACHED_AGENT_SOURCES: frozenset[str] = (VALID_AGENTS - {"auto"}) | {"agent", "nvim"}


def is_cached_agent_lookup(path: Path) -> bool:
    obj, err = read_json_object(path)
    if err is not None:
        return False
    source = obj.get("source")
    if isinstance(source, str) and source.strip().lower() in CACHED_AGENT_SOURCES:
        return True
    status = obj.get("status")
    return isinstance(status, str) and status.strip().lower() == "failed"


def check_user_overrides(data_dir: Path) -> CheckResult:
    shortcuts_dir = data_dir / "shortcuts"
    if not shortcuts_dir.is_dir():
        return CheckResult(
            "OK", "User overrides", f"None ({shortcuts_dir} not created)"
        )
    files = sorted(p for p in shortcuts_dir.glob("*.json") if p.is_file())
    if not files:
        return CheckResult("OK", "User overrides", f"0 files in {shortcuts_dir}")

    user_files = [p for p in files if not is_cached_agent_lookup(p)]
    cached_count = len(files) - len(user_files)
    cached_note = f" ({cached_count} cached agent lookup(s))" if cached_count else ""
    if not user_files:
        return CheckResult(
            "OK",
            "User overrides",
            f"0 user override(s) in {shortcuts_dir}{cached_note}",
        )

    validate_file = load_validator()
    findings: list[str] = []
    for file_path in user_files:
        findings.extend(validate_file(file_path))
    if findings:
        summary = "; ".join(findings[:3])
        extra = f" (+{len(findings) - 3} more)" if len(findings) > 3 else ""
        return CheckResult(
            "FAIL",
            "User overrides",
            f"{len(findings)} validation error(s) across {len(user_files)} user override(s): {summary}{extra}",
        )
    return CheckResult(
        "OK",
        "User overrides",
        f"{len(user_files)} user override(s) validated cleanly in {shortcuts_dir}{cached_note}",
    )


def _check_tool_on_path(binary: str, label: str, missing_note: str) -> CheckResult:
    found = shutil.which(binary)
    return (
        CheckResult("OK", label, found)
        if found
        else CheckResult("WARN", label, missing_note)
    )


def _check_bindings_result(bindings_file: Path, default_dir: Path) -> CheckResult:
    ok_bindings, bindings_msg, conflicts = check_bindings_state(
        bindings_file, default_dir
    )
    if ok_bindings:
        return CheckResult("OK", "Hyprland bindings", bindings_msg)
    status = "FAIL" if conflicts else "WARN"
    return CheckResult(status, "Hyprland bindings", bindings_msg)


def cmd_doctor(args: argparse.Namespace) -> int:
    paths = default_paths()
    bindings_file = (
        Path(args.bindings_file) if args.bindings_file else paths.bindings_file
    )
    default_dir = (
        Path(args.default_bindings_dir)
        if args.default_bindings_dir
        else DEFAULT_OMARCHY_BINDINGS_DIR
    )
    data_dir = Path(args.data_dir) if args.data_dir else paths.data_dir
    prefs_file = Path(args.prefs_file) if args.prefs_file else paths.prefs_file
    config_file = (
        Path(args.config_file) if args.config_file else data_dir / "config.json"
    )
    shell_config = Path(args.shell_config) if args.shell_config else paths.shell_config
    plugin_link = Path(args.plugin_link) if args.plugin_link else paths.plugin_link

    results: list[CheckResult] = [
        *check_plugin_files(REPO_ROOT, plugin_link, shell_config),
        check_library_dir(LIBRARY_DIR),
        _check_tool_on_path(
            "omarchy-default-agent",
            "Default agent",
            "omarchy-default-agent not found on PATH (bundled library still works)",
        ),
        _check_bindings_result(bindings_file, default_dir),
        _check_tool_on_path("herdr", "Herdr", "herdr not found on PATH (optional)"),
        *check_prefs_and_config(prefs_file, config_file),
        check_user_overrides(data_dir),
    ]

    for res in results:
        print(f"[{res.status:<4}] {res.label}: {res.detail}")

    failed = sum(1 for r in results if r.status == "FAIL")
    warned = sum(1 for r in results if r.status == "WARN")
    print(
        f"\nSummary: {len(results) - failed - warned} OK, {warned} WARN, {failed} FAIL"
    )
    return 1 if failed else 0


# ---- CLI parser -------------------------------------------------------------


MENU_ACTIONS: tuple[tuple[str, str], ...] = (
    ("bindings", "Install default Hyprland bindings"),
    ("bindings-dock", "Install default + Omarchy Dock bindings"),
    ("doctor", "Check bindings & run doctor diagnostics"),
    ("rebinds", "Apply layered chord rebinds — keep stock Super+K"),
    (
        "rebinds-super-k",
        "Apply layered chord rebinds + take over Super+K (move old to Super+Ctrl+Alt+K)",
    ),
    ("herdr-apply", "Enable multi-window Herdr tracking (cheatsheet-herdr)"),
    ("herdr-restore", "Restore stock Omarchy Herdr launcher"),
    ("desktop-app", "Install Cheatsheet Configuration in the Omarchy app launcher"),
    ("prefs", "Show current panel preferences"),
    ("quit", "Quit"),
)

DESKTOP_APP_FILENAME = "Cheatsheet Configuration.desktop"
DESKTOP_APP_MARKER = "# >>> ntw.cheatsheet.desktop-app"


def default_desktop_app_path() -> Path:
    data_home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    return data_home / "applications" / DESKTOP_APP_FILENAME


def render_desktop_app_entry(plugin_root: Path) -> str:
    icon_path = plugin_root / "site" / "favicon.svg"
    icon_line = (
        f"Icon={icon_path}"
        if icon_path.is_file()
        else "Icon=preferences-desktop-keyboard"
    )
    return (
        f"{DESKTOP_APP_MARKER}\n"
        "[Desktop Entry]\n"
        "Version=1.0\n"
        "Name=Cheatsheet Configuration\n"
        "Comment=Configure Omarchy Cheatsheet bindings, preferences, and Herdr tracking\n"
        "Exec=omarchy-shell shell call ntw.cheatsheet configure '{}'\n"
        f"{icon_line}\n"
        "Terminal=false\n"
        "StartupNotify=false\n"
        "Type=Application\n"
        "Categories=System;Settings;\n"
        "Keywords=cheatsheet;shortcuts;hotkeys;keybindings;omarchy;\n"
    )


def cmd_desktop_app(args: argparse.Namespace) -> int:
    target = (
        Path(args.desktop_file).expanduser()
        if args.desktop_file
        else default_desktop_app_path()
    )
    plugin_root = Path(args.plugin_root).expanduser() if args.plugin_root else REPO_ROOT
    if args.check:
        if target.is_file() and DESKTOP_APP_MARKER in target.read_text(
            encoding="utf-8", errors="ignore"
        ):
            print(f"OK: {target} is installed.")
            return 0
        print(f"Missing: {target} is not installed.")
        return 1
    if args.remove:
        if not target.exists() and not target.is_symlink():
            print(f"Already removed: {target}")
            return 0
        if target.is_symlink():
            print(
                f"Refusing to remove symlinked desktop file: {target}", file=sys.stderr
            )
            return 1
        text = target.read_text(encoding="utf-8", errors="ignore")
        if DESKTOP_APP_MARKER not in text:
            print(
                f"Refusing to remove unmanaged desktop file: {target}", file=sys.stderr
            )
            return 1
        target.unlink()
        print(f"Removed {target}")
        return 0
    content = render_desktop_app_entry(plugin_root)
    if args.dry_run:
        print(f"Would write {target}:\n{content}")
        return 0
    if target.is_symlink():
        print(
            f"Refusing to overwrite symlinked desktop file: {target}", file=sys.stderr
        )
        return 1
    if target.exists():
        existing_text = target.read_text(encoding="utf-8", errors="ignore")
        if DESKTOP_APP_MARKER not in existing_text:
            print(
                f"Refusing to overwrite unmanaged desktop file: {target}",
                file=sys.stderr,
            )
            return 1
    target.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(target, content)
    print(f"Installed {target}")
    return 0


def _menu_choose(header: str, choices: Sequence[str]) -> str | None:
    gum = shutil.which("gum")
    if gum and sys.stdin.isatty() and sys.stdout.isatty():
        proc = subprocess.run(
            [gum, "choose", "--header", header, *choices],
            check=False,
            text=True,
            stdout=subprocess.PIPE,
        )
        if proc.returncode != 0:
            return None
        return proc.stdout.strip() or None
    print(f"\n{header}")
    for idx, label in enumerate(choices, 1):
        print(f"  {idx}. {label}")
    try:
        raw = input("Select an option (number or Enter to quit): ").strip()
    except (EOFError, KeyboardInterrupt):
        return None
    if not raw or not raw.isdigit():
        return None
    pos = int(raw)
    if 1 <= pos <= len(choices):
        return choices[pos - 1]
    return None


def _menu_confirm(prompt: str) -> bool:
    gum = shutil.which("gum")
    if gum and sys.stdin.isatty() and sys.stdout.isatty():
        proc = subprocess.run([gum, "confirm", prompt], check=False)
        return proc.returncode == 0
    try:
        raw = input(f"{prompt} [y/N]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False
    return raw in {"y", "yes"}


def _reload_hyprland() -> None:
    hyprctl = shutil.which("hyprctl")
    if not hyprctl:
        return
    proc = subprocess.run(
        [hyprctl, "reload"], capture_output=True, text=True, check=False
    )
    if proc.returncode == 0:
        print("Reloaded Hyprland configuration.")


def _run_menu_action(action_id: str) -> int:
    if action_id == "bindings":
        main(["bindings", "--dry-run"])
        if _menu_confirm("Apply default Hyprland bindings?"):
            rc = main(["bindings", "--apply"])
            if rc == 0:
                _reload_hyprland()
            return rc
        return 0
    if action_id == "bindings-dock":
        main(["bindings", "--include-dock", "--dry-run"])
        if _menu_confirm("Apply default + Omarchy Dock bindings?"):
            rc = main(["bindings", "--include-dock", "--apply"])
            if rc == 0:
                _reload_hyprland()
            return rc
        return 0
    if action_id == "doctor":
        main(["bindings", "--check"])
        return main(["doctor"])
    if action_id == "rebinds":
        main(["rebinds", "--dry-run"])
        if _menu_confirm("Apply layered chord rebinds (keep stock Super+K)?"):
            rc = main(["rebinds", "--apply"])
            if rc == 0:
                _reload_hyprland()
            return rc
        return 0
    if action_id == "rebinds-super-k":
        main(["rebinds", "--take-over-super-k", "--dry-run"])
        if _menu_confirm(
            "Apply layered chord rebinds + take over Super+K (moves stock Keybindings to Super+Ctrl+Alt+K)?"
        ):
            rc = main(["rebinds", "--take-over-super-k", "--apply"])
            if rc == 0:
                _reload_hyprland()
            return rc
        return 0
    if action_id == "herdr-apply":
        main(["herdr", "--dry-run"])
        if _menu_confirm("Enable multi-window Herdr tracking (cheatsheet-herdr)?"):
            rc = main(["herdr", "--apply"])
            if rc == 0:
                _reload_hyprland()
            return rc
        return 0
    if action_id == "herdr-restore":
        if _menu_confirm("Restore stock Omarchy Herdr launcher and binding?"):
            rc = main(["herdr", "--restore"])
            if rc == 0:
                _reload_hyprland()
            return rc
        return 0
    if action_id == "desktop-app":
        return main(["desktop-app", "--apply"])
    if action_id == "prefs":
        return main(["prefs", "--show"])
    return 0


PATCHED_HERDR_REPO_URL = "https://github.com/ntwest/ntw-omarchy-herdr-patches.git"
PATCHED_HERDR_COMMIT = "5f8f40e511db295e453dedb00da7a44c6f55106e"


def _patched_herdr_repo_dir(override: str = "") -> Path:
    if override:
        return Path(override).expanduser()
    xdg_data = os.environ.get("XDG_DATA_HOME", "").strip()
    base = Path(xdg_data).expanduser() if xdg_data else Path.home() / ".local/share"
    return base / "ntw-omarchy-herdr-patches" / "repo"


def _check_clean_working_tree(repo_dir: Path) -> tuple[bool, str]:
    status = subprocess.run(
        ["git", "-C", str(repo_dir), "status", "--porcelain", "--ignored"],
        capture_output=True,
        text=True,
        check=False,
    )
    if status.returncode != 0:
        return False, f"Failed to inspect working tree status in {repo_dir}."
    if status.stdout.strip():
        return (
            False,
            f"Refusing to modify or run installer from dirty working tree in {repo_dir}.",
        )
    return True, ""


def _verify_pinned_checkout(repo_dir: Path, expected_commit: str) -> tuple[bool, str]:
    """Verify repo_dir is a clean git checkout at the exact expected commit SHA."""
    if not (repo_dir / ".git").exists():
        return False, f"{repo_dir} is not a git checkout."
    rev = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "--verify", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if rev.returncode != 0:
        return False, f"Failed to read HEAD commit in {repo_dir}."
    actual = rev.stdout.strip()
    if actual != expected_commit:
        return (
            False,
            f"Checkout commit mismatch in {repo_dir}: expected {expected_commit}, got {actual}.",
        )
    return _check_clean_working_tree(repo_dir)


PATCHED_HERDR_CACHE_MARKER = ".cheatsheet-managed-cache"


def cmd_patched_herdr(args: argparse.Namespace) -> int:
    """Clone/checkout pinned ntw-omarchy-herdr-patches commit and run --build or --uninstall."""
    explicit_repo_dir = bool(str(getattr(args, "repo_dir", "") or "").strip())
    repo_dir = _patched_herdr_repo_dir(str(getattr(args, "repo_dir", "") or ""))
    cache_marker = repo_dir.parent / PATCHED_HERDR_CACHE_MARKER
    repo_url = str(getattr(args, "repo_url", "") or PATCHED_HERDR_REPO_URL)
    pinned_commit = PATCHED_HERDR_COMMIT
    dry_run = bool(getattr(args, "dry_run", False))
    removing = bool(getattr(args, "remove", False))
    installing = bool(getattr(args, "install", False))

    if not installing and not removing:
        dry_run = True
        installing = True

    install_sh = repo_dir / "install.sh"

    if removing:
        verified_checkout = False
        if install_sh.is_file():
            ok, err = _verify_pinned_checkout(repo_dir, pinned_commit)
            if not ok and not explicit_repo_dir and cache_marker.is_file():
                # Plugin upgrade bumped PATCHED_HERDR_COMMIT: update clean owned cache
                # to the current pinned commit before running its uninstaller.
                clean_ok, clean_err = _check_clean_working_tree(repo_dir)
                if clean_ok and not dry_run:
                    fetch = subprocess.run(
                        [
                            "git",
                            "-C",
                            str(repo_dir),
                            "fetch",
                            "--no-tags",
                            "origin",
                            pinned_commit,
                        ],
                        check=False,
                    )
                    if fetch.returncode == 0:
                        subprocess.run(
                            [
                                "git",
                                "-C",
                                str(repo_dir),
                                "checkout",
                                "--detach",
                                pinned_commit,
                            ],
                            check=False,
                        )
                        ok, err = _verify_pinned_checkout(repo_dir, pinned_commit)
                elif not clean_ok:
                    err = clean_err
            if not ok:
                print(f"Error: {err}", file=sys.stderr)
                return 1
            verified_checkout = True
            cmd = [str(install_sh), "--uninstall"]
            if dry_run:
                cmd.append("--dry-run")
            res = subprocess.run(cmd, check=False)
            if res.returncode != 0:
                return int(res.returncode)
        elif dry_run:
            print(
                f"[dry-run] No local clone at {repo_dir}; would skip install.sh --uninstall"
            )
        else:
            print(f"No local ntw-omarchy-herdr-patches clone found at {repo_dir}.")
        owned_cache = (
            not explicit_repo_dir and verified_checkout and cache_marker.is_file()
        )
        if not dry_run and repo_dir.exists():
            if owned_cache:
                shutil.rmtree(repo_dir, ignore_errors=True)
                cache_marker.unlink(missing_ok=True)
                print(f"Removed managed repo cache: {repo_dir}")
            elif explicit_repo_dir:
                print(f"Preserved custom --repo-dir: {repo_dir}")
            else:
                print(f"Preserved unmanaged checkout: {repo_dir}")
        elif dry_run and repo_dir.exists() and owned_cache:
            print(f"[dry-run] Would remove managed repo cache: {repo_dir}")
        return 0

    # Installing / building patched Herdr (v0.9.5) from pinned commit
    print(
        "CAUTION: Do NOT report issues from a patched Herdr build to upstream Herdr developers."
    )
    print(
        "Reproduce on stock /usr/bin/herdr first, or report on ntwest/ntw-omarchy-herdr-patches."
    )
    print()

    if dry_run and not install_sh.is_file():
        print(f"[dry-run] Would clone {repo_url} @ {pinned_commit} -> {repo_dir}")
        print(f"[dry-run] Would verify HEAD == {pinned_commit} (clean tree)")
        print(f"[dry-run] Would run {install_sh} --build --dry-run")
        return 0

    if not dry_run:
        if (repo_dir / ".git").exists():
            clean, clean_err = _check_clean_working_tree(repo_dir)
            if not clean:
                print(f"Error: {clean_err}", file=sys.stderr)
                return 1
            print(f"Fetching pinned commit {pinned_commit} in {repo_dir} ...")
            res = subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo_dir),
                    "fetch",
                    "--no-tags",
                    "origin",
                    pinned_commit,
                ],
                check=False,
            )
            if res.returncode != 0:
                print(
                    f"Error: failed to fetch pinned commit {pinned_commit} from {repo_url}.",
                    file=sys.stderr,
                )
                return int(res.returncode)
        else:
            repo_dir.parent.mkdir(parents=True, exist_ok=True)
            print(f"Cloning {repo_url} -> {repo_dir} ...")
            res = subprocess.run(
                ["git", "clone", "--no-checkout", repo_url, str(repo_dir)],
                check=False,
            )
            if res.returncode != 0:
                print(
                    f"Error: failed to clone {repo_url}.",
                    file=sys.stderr,
                )
                return int(res.returncode)
            if not explicit_repo_dir:
                cache_marker.write_text(
                    "managed-by-cheatsheet-setup\n", encoding="utf-8"
                )
            fetch_res = subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo_dir),
                    "fetch",
                    "--no-tags",
                    "origin",
                    pinned_commit,
                ],
                check=False,
            )
            if fetch_res.returncode != 0:
                print(
                    f"Error: failed to fetch pinned commit {pinned_commit} from {repo_url}.",
                    file=sys.stderr,
                )
                return int(fetch_res.returncode)

        checkout_res = subprocess.run(
            [
                "git",
                "-C",
                str(repo_dir),
                "checkout",
                "--detach",
                pinned_commit,
            ],
            check=False,
        )
        if checkout_res.returncode != 0:
            print(
                f"Error: failed to check out pinned commit {pinned_commit}.",
                file=sys.stderr,
            )
            return int(checkout_res.returncode)

    ok, err = _verify_pinned_checkout(repo_dir, pinned_commit)
    if not ok:
        print(f"Error: {err}", file=sys.stderr)
        return 1

    if not install_sh.is_file():
        print(f"Error: {install_sh} not found.", file=sys.stderr)
        return 1

    cmd = [str(install_sh), "--build"]
    if dry_run:
        cmd.append("--dry-run")
    res = subprocess.run(cmd, check=False)
    return int(res.returncode)


def cmd_menu(args: argparse.Namespace) -> int:
    if getattr(args, "list_actions", False):
        for action_id, label in MENU_ACTIONS:
            if action_id != "quit":
                print(f"{action_id}\t{label}")
        return 0
    label_to_id = {label: action_id for action_id, label in MENU_ACTIONS}
    labels = [label for _, label in MENU_ACTIONS]
    while True:
        choice = _menu_choose("Omarchy Cheatsheet Setup", labels)
        if choice is None or label_to_id.get(choice) == "quit":
            return 0
        action_id = label_to_id[choice]
        print()
        _run_menu_action(action_id)
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            return 0
        if not _menu_confirm("Return to setup menu?"):
            return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cheatsheet-setup.py",
        description="Customize omarchy-cheatsheet Hyprland bindings, overrides, preferences, and verify install health.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_bind = sub.add_parser(
        "bindings", help="Generate, check, apply, or remove Hyprland bindings."
    )
    p_bind.add_argument(
        "--prefix",
        default=DEFAULT_PREFIX,
        help=f'Modifier prefix (default: "{DEFAULT_PREFIX}")',
    )
    p_bind.add_argument(
        "--bindings-file", default="", help="Path to Hyprland bindings.lua"
    )
    p_bind.add_argument(
        "--default-bindings-dir",
        default="",
        help="Path to Omarchy default bindings directory",
    )
    mode = p_bind.add_mutually_exclusive_group()
    mode.add_argument(
        "--check",
        action="store_true",
        help="Exit 0 if cheatsheet bindings are present and conflict-free, 1 otherwise",
    )
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Print generated block and conflict report without writing (default)",
    )
    mode.add_argument(
        "--apply",
        action="store_true",
        help="Write or update the managed block atomically",
    )
    mode.add_argument(
        "--remove", action="store_true", help="Remove only the managed block"
    )
    p_bind.add_argument(
        "--include-dock",
        action="store_true",
        help="Also include optional Omarchy dock visibility and position hotkeys",
    )
    p_bind.add_argument(
        "--layout",
        choices=("us", "iso", "auto"),
        default="us",
        help="Key layout profile: us (default), iso (avoids shifted /, =, - on Euro layouts), or auto",
    )
    p_bind.add_argument(
        "--force",
        action="store_true",
        help="Write even when binding conflicts are detected",
    )
    p_bind.set_defaults(func=cmd_bindings)

    p_reb = sub.add_parser(
        "rebinds",
        help="Install or remove the recommended layered SUPER desktop rebinds overlay.",
    )
    p_reb.add_argument(
        "--bindings-file", default="", help="Path to Hyprland bindings.lua"
    )
    p_reb.add_argument(
        "--overlay-file",
        default="",
        help="Path to write cheatsheet-keyboard.lua (defaults next to bindings.lua)",
    )
    p_reb.add_argument(
        "--layout",
        choices=("us", "iso", "auto"),
        default="us",
        help="Key layout profile: us (default), iso (uses physical code:34/35 for group reorder), or auto",
    )
    p_reb.add_argument(
        "--take-over-super-k",
        action="store_true",
        help="Swap Super + K to toggle Omarchy Cheatsheet and move Omarchy's built-in Keybindings menu to Super + Ctrl + Alt + K",
    )
    p_reb.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing unmanaged overlay file on --apply",
    )
    reb_mode = p_reb.add_mutually_exclusive_group()
    reb_mode.add_argument(
        "--check",
        action="store_true",
        help="Exit 0 if the recommended rebinds overlay and hook are present",
    )
    reb_mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the overlay and bindings.lua loader block without writing (default)",
    )
    reb_mode.add_argument(
        "--apply",
        action="store_true",
        help="Write cheatsheet-keyboard.lua and register it in bindings.lua atomically",
    )
    reb_mode.add_argument(
        "--remove",
        action="store_true",
        help="Remove the managed loader block and cheatsheet-keyboard.lua",
    )
    p_reb.set_defaults(func=cmd_rebinds)

    p_herdr = sub.add_parser(
        "herdr",
        help="Switch Omarchy's Herdr launcher/hotkey to per-window tracking or restore stock Omarchy.",
    )
    p_herdr.add_argument(
        "--bindings-file", default="", help="Path to Hyprland bindings.lua"
    )
    p_herdr.add_argument(
        "--bin-dir",
        default="",
        help="Directory for cheatsheet-herdr wrappers (default ~/.local/bin)",
    )
    p_herdr.add_argument(
        "--applications-dir",
        default="",
        help="Directory for Herdr.desktop override (default ~/.local/share/applications)",
    )
    p_herdr.add_argument(
        "--force",
        action="store_true",
        help="Overwrite unmanaged launcher, wrapper, or desktop files on --apply",
    )
    herdr_mode = p_herdr.add_mutually_exclusive_group()
    herdr_mode.add_argument(
        "--check",
        action="store_true",
        help="Exit 0 if the cheatsheet per-window Herdr launcher is active",
    )
    herdr_mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the wrapper, desktop override, and bindings block without writing (default)",
    )
    herdr_mode.add_argument(
        "--apply",
        action="store_true",
        help="Switch Omarchy's Herdr launcher and SUPER + CTRL + RETURN to cheatsheet-herdr",
    )
    herdr_mode.add_argument(
        "--restore",
        "--remove",
        dest="restore",
        action="store_true",
        help="Restore stock Omarchy Herdr launcher and SUPER + CTRL + RETURN binding",
    )
    p_herdr.set_defaults(func=cmd_herdr)

    p_ovr = sub.add_parser(
        "override", help="Scaffold, validate, and mark per-app shortcut overrides."
    )
    p_ovr.add_argument("key", help="App key or name (e.g. tui:yazi, app:firefox, yazi)")
    p_ovr.add_argument(
        "--extract",
        action="store_true",
        help="Run shortcut_extractor.py instead of copying from library/",
    )
    p_ovr.add_argument(
        "--mark-checked",
        nargs="?",
        const="",
        default=None,
        metavar="NOTE",
        help='Validate and set "source": "user" and "checked": NOTE (defaults to today)',
    )
    p_ovr.add_argument(
        "--data-dir", default="", help="Override ~/.local/share/omarchy-cheatsheet"
    )
    p_ovr.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing override file when scaffolding",
    )
    p_ovr.set_defaults(func=cmd_override)

    p_prefs = sub.add_parser(
        "prefs", help="Inspect or update panel preferences and agent config."
    )
    p_prefs.add_argument(
        "--rail-width",
        type=int,
        default=None,
        help="Vertical rail width in px (0 = auto)",
    )
    p_prefs.add_argument(
        "--horizontal-height",
        type=int,
        default=None,
        help="Horizontal dock height in px (0 = auto)",
    )
    p_prefs.add_argument(
        "--keep-tab",
        type=parse_bool_flag,
        default=None,
        metavar="true|false",
        help="Keep selected tab when switching windows",
    )
    p_prefs.add_argument(
        "--hide-xf86",
        type=parse_bool_flag,
        default=None,
        metavar="true|false",
        help="Hide XF86 media/hardware keys in Desktop bindings",
    )
    p_prefs.add_argument(
        "--agent",
        default=None,
        help='Preferred lookup agent (e.g. "auto", "claude", "codex")',
    )
    p_prefs.add_argument(
        "--show", action="store_true", help="Show current preferences and config"
    )
    p_prefs.add_argument(
        "--prefs-file", default="", help="Path to cheatsheet-prefs.json"
    )
    p_prefs.add_argument(
        "--config-file", default="", help="Path to omarchy-cheatsheet config.json"
    )
    p_prefs.set_defaults(func=cmd_prefs)

    p_doc = sub.add_parser(
        "doctor", help="Run a fresh-install and customization health check."
    )
    p_doc.add_argument("--bindings-file", default="", help="Path to bindings.lua")
    p_doc.add_argument(
        "--default-bindings-dir",
        default="",
        help="Path to Omarchy default bindings directory",
    )
    p_doc.add_argument(
        "--data-dir", default="", help="Override ~/.local/share/omarchy-cheatsheet"
    )
    p_doc.add_argument("--prefs-file", default="", help="Path to cheatsheet-prefs.json")
    p_doc.add_argument("--config-file", default="", help="Path to config.json")
    p_doc.add_argument("--shell-config", default="", help="Path to shell.json")
    p_doc.add_argument(
        "--plugin-link", default="", help="Path to installed plugin symlink"
    )
    p_doc.set_defaults(func=cmd_doctor)

    p_menu = sub.add_parser(
        "menu", help="Launch the interactive setup menu (gum/terminal)."
    )
    p_menu.add_argument(
        "--list-actions",
        action="store_true",
        help="List available interactive menu actions and exit",
    )
    p_menu.set_defaults(func=cmd_menu)

    p_app = sub.add_parser(
        "desktop-app",
        help="Install or remove the Cheatsheet Configuration app launcher entry.",
    )
    app_mode = p_app.add_mutually_exclusive_group()
    app_mode.add_argument(
        "--apply", action="store_true", help="Write Cheatsheet Configuration.desktop"
    )
    app_mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview the desktop file without writing",
    )
    app_mode.add_argument(
        "--check", action="store_true", help="Check whether the launcher entry exists"
    )
    app_mode.add_argument(
        "--remove", action="store_true", help="Remove the managed launcher entry"
    )
    p_app.add_argument("--desktop-file", default="", help="Override desktop file path")
    p_app.add_argument("--plugin-root", default="", help="Override plugin directory")
    p_app.set_defaults(func=cmd_desktop_app)

    p_ph = sub.add_parser(
        "patched-herdr",
        help="Build/install or remove patched Herdr (v0.9.5) via ntw-omarchy-herdr-patches.",
    )
    ph_mode = p_ph.add_mutually_exclusive_group()
    ph_mode.add_argument(
        "--install",
        "--build",
        dest="install",
        action="store_true",
        help="Clone/update ntw-omarchy-herdr-patches, build Herdr v0.9.5 into ~/.local/bin/herdr, and install helpers/config",
    )
    ph_mode.add_argument(
        "--remove",
        "--uninstall",
        dest="remove",
        action="store_true",
        help="Remove patched ~/.local/bin/herdr, helpers, config block, and override; restore stock Herdr",
    )
    p_ph.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview build or removal steps without modifying files",
    )
    p_ph.add_argument(
        "--repo-dir",
        default="",
        help="Override local ntw-omarchy-herdr-patches checkout directory",
    )
    p_ph.add_argument(
        "--repo-url",
        default=PATCHED_HERDR_REPO_URL,
        help="Override ntw-omarchy-herdr-patches git URL",
    )
    p_ph.set_defaults(func=cmd_patched_herdr)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    func = cast("Callable[[argparse.Namespace], int]", args.func)
    return func(args)


if __name__ == "__main__":
    raise SystemExit(main())
