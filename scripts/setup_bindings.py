"""Lua bindings and recommended rebinds overlay helpers for cheatsheet-setup."""

from __future__ import annotations

import contextlib
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import argparse
    from collections.abc import Sequence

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

LUA_BIND_RE = re.compile(r"""\bo\.bind(?:_[A-Za-z0-9_]+)?\s*\(\s*(["'])([^"']+)\1""")
LUA_UNBIND_RE = re.compile(r"""\bhl\.unbind\s*\(\s*(["'])([^"']+)\1""")
SANITIZE_KEY_RE = re.compile(r"[^A-Za-z0-9._-]+")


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


def default_config_home() -> Path:
    config_env = os.environ.get("XDG_CONFIG_HOME", "").strip()
    return Path(config_env) if config_env else Path.home() / ".config"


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


def lua_quote(value: str) -> str:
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
        f"o.bind({lua_quote(chord)}, {lua_quote(desc)}, {lua_quote(cmd)})"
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
    target = lua_quote(str(keyboard_file.expanduser().resolve()))
    return "\n".join(
        [
            BLOCK_START,
            CHEATSHEET_KEYBOARD_HEADER,
            f"pcall(dofile, {target})",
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


def _check_managed_bindings(
    bindings_file: Path,
    default_bindings_dir: Path,
    lines: list[str],
    span: tuple[int, int],
) -> tuple[bool, str, list[BindingConflict]]:
    loader_target = _extract_loader_target(lines, span)
    if loader_target is None:
        block_bindings = _scan_managed_block(lines, span, bindings_file)
        if not block_bindings:
            return False, "Managed block is present but contains no bindings", []
        detail = "Managed block present"
    else:
        if not loader_target.is_file():
            return False, f"Managed loader points to missing file: {loader_target}", []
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
        detail = f"Managed bindings present in {loader_target}"

    existing = collect_existing_bindings(bindings_file, default_bindings_dir)
    conflicts = find_conflicts([binding.chord for binding in block_bindings], existing)
    if conflicts:
        return False, format_conflicts(conflicts), conflicts
    return True, f"{detail} ({len(block_bindings)} bindings, 0 conflicts)", []


def check_bindings_state(
    bindings_file: Path, default_bindings_dir: Path
) -> tuple[bool, str, list[BindingConflict]]:
    if not bindings_file.is_file():
        return False, f"Bindings file not found: {bindings_file}", []

    lines = bindings_file.read_text(encoding="utf-8").splitlines()
    span = find_managed_block_span(lines)
    if span is not None:
        return _check_managed_bindings(bindings_file, default_bindings_dir, lines, span)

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
    default_bindings_file = default_config_home() / "hypr" / "bindings.lua"
    bindings_file = (
        (Path(args.bindings_file) if args.bindings_file else default_bindings_file)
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

    layout = resolve_layout_choice(args.layout, default_config_home())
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
    target = lua_quote(str(overlay_file.expanduser().resolve()))
    return "\n".join(
        [
            REBINDS_BLOCK_START,
            REBINDS_OVERLAY_HEADER,
            f"pcall(dofile, {target})",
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


def read_bindings_for_edit(bindings_file: Path) -> str | None:
    if not bindings_file.is_file():
        return ""
    try:
        return bindings_file.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        print(
            f"Refusing to modify non-UTF-8 bindings file: {bindings_file}",
            file=sys.stderr,
        )
        return None


def _remove_rebinds_overlay(
    overlay_file: Path, *, overlay_is_symlink: bool
) -> tuple[bool, bool]:
    if not overlay_file.is_file():
        return False, False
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
        return True, True

    stripped, removed = remove_block(
        existing_overlay, REBINDS_OVERLAY_BLOCK_START, REBINDS_OVERLAY_BLOCK_END
    )
    if removed:
        if not overlay_is_symlink and _keyboard_file_has_only_header(stripped):
            overlay_file.unlink()
            return True, True
        atomic_write_text(overlay_file, stripped)
    if not has_bindings_block:
        print(
            f"Preserved unmanaged overlay file (missing managed header): {overlay_file}"
        )
    return removed, False


def _remove_rebinds(
    bindings_file: Path, overlay_file: Path, *, overlay_is_symlink: bool
) -> int:
    bindings_text = read_bindings_for_edit(bindings_file)
    if bindings_text is None:
        return 1
    updated, removed = remove_block(
        bindings_text, REBINDS_BLOCK_START, REBINDS_BLOCK_END
    )
    if removed:
        atomic_write_text(bindings_file, updated)
    overlay_changed, overlay_unlinked = _remove_rebinds_overlay(
        overlay_file, overlay_is_symlink=overlay_is_symlink
    )
    if overlay_unlinked:
        _remove_stale_keyboard_loader(bindings_file, updated, overlay_file)
    changed = removed or overlay_changed
    print(
        f"Removed recommended rebinds overlay ({overlay_file})."
        if changed
        else "No recommended rebinds overlay installed."
    )
    return 0


def _remove_stale_keyboard_loader(
    bindings_file: Path, bindings_text: str, overlay_file: Path
) -> None:
    lines = bindings_text.splitlines()
    span = find_managed_block_span(lines)
    if span is None:
        return
    target = _extract_loader_target(lines, span)
    if target is not None and target.resolve() == overlay_file:
        updated, removed = remove_managed_block(bindings_text)
        if removed:
            atomic_write_text(bindings_file, updated)


def _has_rebinds_overlay(
    overlay_file: Path, layout: str, take_over_super_k: bool
) -> bool:
    if not overlay_file.is_file():
        return False
    existing = overlay_file.read_text(encoding="utf-8", errors="ignore")
    if _is_managed_rebinds_overlay(overlay_file):
        return not take_over_super_k or (
            'bind("SUPER + K", "Cheat sheet"' in existing
            and 'menu = "learn.keybindings"' in existing
        )
    missing_unbinds, missing_binds = _inspect_rebinds_overlay(
        existing, layout, take_over_super_k
    )
    return bool(existing.strip()) and not missing_unbinds and not missing_binds


def _check_rebinds(
    bindings_file: Path,
    overlay_file: Path,
    hook: str,
    layout: str,
    *,
    take_over_super_k: bool,
) -> int:
    has_overlay = _has_rebinds_overlay(overlay_file, layout, take_over_super_k)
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
    print(f"Recommended rebinds not active (overlay={has_overlay}, hook={has_hook}).")
    return 1


def _find_legacy_rebinds_overlay(
    bindings_file: Path,
    overlay_file: Path,
    current: str,
    layout: str,
    *,
    take_over_super_k: bool,
) -> Path | None:
    legacy_shared = (bindings_file.parent / "shared-keyboard.lua").resolve()
    if not legacy_shared.is_file() or not _bindings_loads_overlay(
        current, legacy_shared, render_rebinds_hook(legacy_shared)
    ):
        return None
    shared_text = legacy_shared.read_text(encoding="utf-8", errors="ignore")
    missing_unbinds, missing_binds = _inspect_rebinds_overlay(
        shared_text, layout, take_over_super_k
    )
    existing_has_rebinds = (
        overlay_file.is_file()
        and REBINDS_BLOCK_START
        in overlay_file.read_text(encoding="utf-8", errors="ignore")
    )
    if not missing_unbinds and not missing_binds and not existing_has_rebinds:
        return legacy_shared
    return None


def _write_rebinds_hook(bindings_file: Path, current: str, hook: str) -> None:
    atomic_write_text(
        bindings_file,
        apply_block(current, hook, REBINDS_BLOCK_START, REBINDS_BLOCK_END),
    )


def _extend_unmanaged_rebinds_overlay(
    bindings_file: Path,
    overlay_file: Path,
    current: str,
    hook: str,
    layout: str,
    *,
    take_over_super_k: bool,
) -> int:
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
            _write_rebinds_hook(bindings_file, current, hook)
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
        _write_rebinds_hook(bindings_file, current, hook)
    print(
        f"Preserved existing {overlay_file} and added {len(missing_unbinds)} missing unbind(s) "
        f"and {len(missing_binds)} missing binding(s)."
    )
    return 0


def _write_managed_rebinds_overlay(
    overlay_file: Path, layout: str, *, take_over_super_k: bool
) -> None:
    block = render_rebinds_overlay_block(layout, take_over_super_k)
    overlay_text = block + "\n"
    if overlay_file.is_file():
        try:
            existing_overlay = overlay_file.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            existing_overlay = ""
        if find_managed_block_span(existing_overlay.splitlines()) is not None:
            overlay_text = apply_block(
                existing_overlay,
                block,
                REBINDS_OVERLAY_BLOCK_START,
                REBINDS_OVERLAY_BLOCK_END,
            )
    atomic_write_text(overlay_file, overlay_text)


def _apply_rebinds(
    args: argparse.Namespace,
    bindings_file: Path,
    overlay_file: Path,
    hook: str,
    layout: str,
    *,
    take_over_super_k: bool,
) -> int:
    current = read_bindings_for_edit(bindings_file)
    if current is None:
        return 1
    if not args.overlay_file and not args.force:
        legacy = _find_legacy_rebinds_overlay(
            bindings_file,
            overlay_file,
            current,
            layout,
            take_over_super_k=take_over_super_k,
        )
        if legacy is not None:
            print(
                f"All recommended layered chord rebinds are already active via {legacy} "
                f"(no changes needed)."
            )
            return 0
    if (
        overlay_file.is_file()
        and not _is_managed_keyboard_file(overlay_file)
        and not args.force
    ):
        return _extend_unmanaged_rebinds_overlay(
            bindings_file,
            overlay_file,
            current,
            hook,
            layout,
            take_over_super_k=take_over_super_k,
        )

    _write_managed_rebinds_overlay(
        overlay_file, layout, take_over_super_k=take_over_super_k
    )
    if not _bindings_loads_overlay(current, overlay_file, hook):
        _write_rebinds_hook(bindings_file, current, hook)
    print(f"Wrote {overlay_file} and registered loader in {bindings_file}.")
    return 0


def cmd_rebinds(args: argparse.Namespace) -> int:
    config_home = default_config_home()
    layout = resolve_layout_choice(args.layout, config_home)
    bindings_file = (
        (
            Path(args.bindings_file)
            if args.bindings_file
            else config_home / "hypr" / "bindings.lua"
        )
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
        return _remove_rebinds(
            bindings_file, overlay_file, overlay_is_symlink=overlay_is_symlink
        )
    if args.check:
        return _check_rebinds(
            bindings_file,
            overlay_file,
            hook,
            layout,
            take_over_super_k=take_over_super_k,
        )
    if args.apply:
        return _apply_rebinds(
            args,
            bindings_file,
            overlay_file,
            hook,
            layout,
            take_over_super_k=take_over_super_k,
        )

    print(f"-- Overlay file: {overlay_file}")
    print(overlay_text.rstrip())
    print()
    print(f"-- Loader block for {bindings_file}:")
    print(hook)
    return 0
