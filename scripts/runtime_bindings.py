#!/usr/bin/env python3
"""Register the default cheatsheet bindings for the current Hyprland session."""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

from setup_bindings import (
    DEFAULT_PREFIX,
    default_config_home,
    generate_bindings,
    lua_quote,
    normalize_chord,
    resolve_layout_choice,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

OWNER_PATTERN = re.compile(r"[0-9]{19}")
STATE_NAME = "_ntwCheatSheetBindings"
MODIFIER_MASKS = {
    "SHIFT": 1,
    "CTRL": 4,
    "ALT": 8,
    "SUPER": 64,
}


@dataclass(frozen=True)
class HyprlandBind:
    """The collision-relevant part of one `hyprctl binds` record."""

    modmask: int
    key: str
    keycode: int
    ignores_modifiers: bool
    catches_all: bool


def _canonical_key(key: str) -> str:
    aliases = {"prior": "pageup", "next": "pagedown"}
    compact = key.replace("_", "").casefold()
    return aliases.get(compact, compact)


def parse_hyprctl_binds(text: str) -> list[HyprlandBind] | None:
    """Parse the stable fields in `hyprctl binds` human-readable output."""

    records: list[HyprlandBind] = []
    blocks = re.split(r"(?m)^bind\s*$", text)
    for block in blocks[1:]:
        modmask = re.search(r"(?m)^\s*modmask:\s*(\d+)\s*$", block)
        key = re.search(r"(?m)^\s*key:\s*(.*?)\s*$", block)
        keycode = re.search(r"(?m)^\s*keycode:\s*(\d+)\s*$", block)
        catches_all = re.search(r"(?m)^\s*catchall:\s*(true|false)\s*$", block)
        if modmask is None or key is None or keycode is None or catches_all is None:
            return None
        flags = re.search(r"(?m)^[ \t]*flags:[ \t]*(.*?)[ \t]*$", block)
        if flags is None:
            return None
        records.append(
            HyprlandBind(
                modmask=int(modmask.group(1)),
                key=_canonical_key(key.group(1).split("+")[-1].strip()),
                keycode=int(keycode.group(1)),
                ignores_modifiers="ignore_mods" in flags.group(1),
                catches_all=catches_all.group(1) == "true",
            )
        )
    if text.strip() and not records:
        return None
    return records


def collides(chord: str, binding: HyprlandBind) -> bool:
    """Return whether a registered binding might receive this chord."""

    modifiers, target_key = normalize_chord(chord)
    target_mask = sum(MODIFIER_MASKS[modifier] for modifier in modifiers)
    key_matches = binding.key == _canonical_key(target_key)
    if binding.ignores_modifiers and (
        key_matches or binding.keycode or binding.catches_all
    ):
        return True
    if binding.modmask != target_mask:
        return False
    if binding.catches_all or binding.keycode:
        return True
    return key_matches


def _hyprctl(*args: str) -> str | None:
    try:
        result = subprocess.run(
            ["hyprctl", *args],
            capture_output=True,
            check=True,
            text=True,
            timeout=3,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout


def _claim_source(owner: str) -> str:
    quoted_owner = lua_quote(owner)
    return f"""local state = hl.{STATE_NAME}
if state and state.owner == {quoted_owner} then
  return state.active and state.applied and "ready" or "stale"
end
if state and state.owner > {quoted_owner} then return "stale" end
if state and state.active and state.handles then
  for _, handle in ipairs(state.handles) do
    if tostring(handle) ~= "HL.Keybind(expired)" then handle:remove() end
  end
end
hl.{STATE_NAME} = {{ owner = {quoted_owner}, active = true, applied = false, handles = {{}} }}
return "claimed"
"""


def _apply_source(owner: str, bindings: Sequence[tuple[str, str, str]]) -> str:
    entries = ",\n".join(
        f"{{ chord = {lua_quote(chord)}, description = {lua_quote(description)}, "
        f"command = {lua_quote(command)} }}"
        for chord, description, command in bindings
    )
    quoted_owner = lua_quote(owner)
    return f"""local state = hl.{STATE_NAME}
if not state or not state.active or state.owner ~= {quoted_owner} then return "stale" end
for _, entry in ipairs({{{entries}}}) do
  table.insert(state.handles, hl.bind(entry.chord, hl.dsp.exec_cmd(entry.command), {{ description = entry.description }}))
end
state.applied = true
return "applied"
"""


def _deactivate(owner: str) -> None:
    quoted_owner = lua_quote(owner)
    _hyprctl(
        "eval",
        f"""local state = hl.{STATE_NAME}
if state and state.owner == {quoted_owner} then
  if state.handles then
    for _, handle in ipairs(state.handles) do
      if tostring(handle) ~= "HL.Keybind(expired)" then handle:remove() end
    end
  end
  state.active = false
end""",
    )


def register(owner: str) -> int:
    """Claim the binding state and add each still-unclaimed default chord."""

    if OWNER_PATTERN.fullmatch(owner) is None:
        print(
            "runtime binding owner must be exactly 19 decimal digits", file=sys.stderr
        )
        return 2
    claim = (_hyprctl("repl", _claim_source(owner)) or "").strip()
    if claim in ("ready", "stale"):
        return 0
    if claim != "claimed":
        print("could not claim Hyprland runtime bindings", file=sys.stderr)
        return 1

    snapshot = _hyprctl("binds")
    existing = None if snapshot is None else parse_hyprctl_binds(snapshot)
    if existing is None:
        _deactivate(owner)
        print("could not read Hyprland bindings with modifier flags", file=sys.stderr)
        return 1

    layout = resolve_layout_choice("auto", default_config_home())
    requested = generate_bindings(DEFAULT_PREFIX, layout=layout)
    available = [
        entry
        for entry in requested
        if not any(collides(entry[0], binding) for binding in existing)
    ]
    if (_hyprctl("eval", _apply_source(owner, available)) or "").strip() != "ok":
        _deactivate(owner)
        print("could not apply Hyprland runtime bindings", file=sys.stderr)
        return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("usage: runtime_bindings.py OWNER", file=sys.stderr)
        return 2
    return register(args[0])


if __name__ == "__main__":
    raise SystemExit(main())
