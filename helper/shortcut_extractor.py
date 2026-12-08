#!/usr/bin/env python3
"""Deterministic Linux keyboard shortcut extractor.

Inspects installed desktop entries, Arch packages (pacman), Qt/QML files and
compiled Qt ELF binaries, GTK/GNOME/Adwaita .ui XML / .gresource / accels,
KDE KXMLGUI *ui.rc / *rc [Shortcuts], user/system config files (TOML, JSON,
INI/conf, YAML, Lua/keymaps), man pages, --help output, and package docs.

Usage:
    python3 shortcut_extractor.py <target> [--kind gui|tui|web]
                                  [--package PKG] [--desktop PATH] [--json]

Importable API:
    from shortcut_extractor import extract_app_evidence
    evidence = extract_app_evidence(app_dict)
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlparse

HOME = Path.home()
XDG_CONFIG_HOME = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config")
APP_DIRS = [
    HOME / ".local/share/applications",
    Path("/usr/local/share/applications"),
    Path("/usr/share/applications"),
    HOME / ".local/share/flatpak/exports/share/applications",
    Path("/var/lib/flatpak/exports/share/applications"),
]

LAUNCH_WRAPPERS = {
    "uwsm",
    "uwsm-app",
    "setsid",
    "env",
    "app",
    "--",
    "nohup",
    "nice",
    "ionice",
    "gamemoderun",
    "prime-run",
    "mangohud",
    "flatpak",
}
TERMINAL_LAUNCHERS = {
    "xdg-terminal-exec",
    "omarchy-launch-tui",
    "omarchy-launch-or-focus-tui",
    "foot",
    "alacritty",
    "kitty",
    "ghostty",
    "wezterm-gui",
    "konsole",
    "gnome-terminal",
    "xterm",
    "st",
}
INTERPRETERS = {
    "python",
    "python3",
    "node",
    "bun",
    "deno",
    "ruby",
    "perl",
    "uv",
    "uvx",
    "npx",
    "sh",
    "bash",
    "zsh",
}

MAX_FILE_BYTES = 256 * 1024
MAX_ELF_BYTES = 20 * 1024 * 1024
MAX_ELF_BINDINGS = 60
MAX_HELP_CHARS = 6000
MAX_MANUAL_CHARS = 12000
MAX_DOC_CHARS = 4000
MAX_DOCS = 5
MAX_CONFIG_FILES = 20
MAX_GRESOURCE_ENTRIES = 20
MAX_PKG_FILES_PER_KIND = 25
SUBPROCESS_TIMEOUT = 5

URL_RE = re.compile(r"https?://[^\s\"'<>]+")
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|.\x08")

# ---- Secret and CLI-flag filtering ------------------------------------------

SECRET_NAME_RE = re.compile(
    r"(?:^|[_\-.\s/])("
    r"pass(?:word|wd|phrase)?|secret|token|api[_\-]?key|private[_\-]?key|"
    r"auth(?:[_\-]?(?:key|token|header|secret))?|credential|cookie|bearer|"
    r"session[_\-]?id|access[_\-]?key|client[_\-]?secret|oauth|jwt|ssh[_\-]?key|"
    r"gpg[_\-]?key|dsn|webhook|license[_\-]?key|encryption[_\-]?key"
    r")(?:$|[_\-.\s/])",
    re.IGNORECASE,
)

SECRET_VALUE_RE = re.compile(
    r"^(?:"
    r"sk-[A-Za-z0-9_\-]{16,}|"
    r"gh[pousr]_[A-Za-z0-9]{20,}|"
    r"xox[baprs]-[A-Za-z0-9\-]{16,}|"
    r"AKIA[0-9A-Z]{16}|"
    r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}|"
    r"Bearer\s+\S{12,}|"
    r"[A-Fa-f0-9]{32,}|"
    r"[A-Za-z0-9+/=_\-]{36,}"
    r")$"
)

SECRET_FILENAME_RE = re.compile(
    r"(?:token|secret|password|passwd|auth|cred|cookie|history|cache|session|keychain|keyring)",
    re.IGNORECASE,
)

CLI_FLAG_RE = re.compile(
    r"^(?:"
    r"--[A-Za-z0-9][A-Za-z0-9_\-]*(?:[=\s].*)?|"
    r"-[A-Za-z0-9?]$|"
    r"-[A-Za-z0-9?],\s*--[A-Za-z0-9].*|"
    r"-[A-Za-z0-9?]\s+(?:<[^>]+>|[A-Z][A-Z0-9_]+|--[A-Za-z0-9]).*|"
    r"-[A-Za-z0-9]{2,}$"
    r")$"
)

# ---- Key normalization tables -----------------------------------------------

QT_STANDARD_KEYS: dict[str, str] = {
    "HelpContents": "F1",
    "WhatsThis": "Shift+F1",
    "Open": "Ctrl+O",
    "Close": "Ctrl+W",
    "Save": "Ctrl+S",
    "New": "Ctrl+N",
    "Delete": "Delete",
    "Cut": "Ctrl+X",
    "Copy": "Ctrl+C",
    "Paste": "Ctrl+V",
    "Undo": "Ctrl+Z",
    "Redo": "Ctrl+Shift+Z",
    "Back": "Alt+Left",
    "Forward": "Alt+Right",
    "Refresh": "F5",
    "ZoomIn": "Ctrl++",
    "ZoomOut": "Ctrl+-",
    "Print": "Ctrl+P",
    "AddTab": "Ctrl+T",
    "NextChild": "Ctrl+Tab",
    "PreviousChild": "Ctrl+Shift+Tab",
    "Find": "Ctrl+F",
    "FindNext": "F3",
    "FindPrevious": "Shift+F3",
    "Replace": "Ctrl+H",
    "SelectAll": "Ctrl+A",
    "Bold": "Ctrl+B",
    "Italic": "Ctrl+I",
    "Underline": "Ctrl+U",
    "Quit": "Ctrl+Q",
    "SaveAs": "Ctrl+Shift+S",
    "Preferences": "Ctrl+,",
    "FullScreen": "F11",
    "Cancel": "Esc",
    "Deselect": "Ctrl+Shift+A",
}

QT_KEY_NAMES: dict[str, str] = {
    "Escape": "Esc",
    "Return": "Enter",
    "Enter": "Enter",
    "Backtab": "Shift+Tab",
    "Backspace": "Backspace",
    "Space": "Space",
    "Tab": "Tab",
    "Delete": "Delete",
    "Insert": "Insert",
    "Home": "Home",
    "End": "End",
    "PageUp": "PageUp",
    "PageDown": "PageDown",
    "Left": "Left",
    "Right": "Right",
    "Up": "Up",
    "Down": "Down",
    "Plus": "+",
    "Minus": "-",
    "Equal": "=",
    "Slash": "/",
    "Backslash": "\\",
    "Comma": ",",
    "Period": ".",
    "Semicolon": ";",
    "Colon": ":",
    "Question": "?",
    "BracketLeft": "[",
    "BracketRight": "]",
    "QuoteLeft": "`",
}

MODIFIER_MAP: dict[str, str] = {
    "primary": "Ctrl",
    "control": "Ctrl",
    "ctrl": "Ctrl",
    "ctl": "Ctrl",
    "c": "Ctrl",
    "shift": "Shift",
    "s": "Shift",
    "alt": "Alt",
    "mod1": "Alt",
    "m": "Alt",
    "meta": "Super",
    "super": "Super",
    "mod4": "Super",
    "win": "Super",
    "cmd": "Super",
    "command": "Super",
    "controlmodifier": "Ctrl",
    "shiftmodifier": "Shift",
    "altmodifier": "Alt",
    "metamodifier": "Super",
    "gdk_control_mask": "Ctrl",
    "gdk_shift_mask": "Shift",
    "gdk_mod1_mask": "Alt",
    "gdk_super_mask": "Super",
    "gdk_meta_mask": "Super",
}

SPECIAL_KEY_NAMES: dict[str, str] = {
    "escape": "Esc",
    "esc": "Esc",
    "return": "Enter",
    "enter": "Enter",
    "kp_enter": "Enter",
    "space": "Space",
    "tab": "Tab",
    "iso_left_tab": "Shift+Tab",
    "backtab": "Shift+Tab",
    "backspace": "Backspace",
    "delete": "Delete",
    "del": "Delete",
    "insert": "Insert",
    "home": "Home",
    "end": "End",
    "page_up": "PageUp",
    "pageup": "PageUp",
    "prior": "PageUp",
    "page_down": "PageDown",
    "pagedown": "PageDown",
    "next": "PageDown",
    "left": "Left",
    "right": "Right",
    "up": "Up",
    "down": "Down",
    "plus": "+",
    "minus": "-",
    "equal": "=",
    "comma": ",",
    "period": ".",
    "slash": "/",
    "backslash": "\\",
    "question": "?",
    "grave": "`",
    "asciitilde": "~",
    "bracketleft": "[",
    "bracketright": "]",
    "semicolon": ";",
    "colon": ":",
}


def is_cli_flag(token: str) -> bool:
    """Return True if token looks like a CLI flag rather than a keybinding."""
    s = token.strip()
    if not s:
        return True
    if CLI_FLAG_RE.match(s):
        return True
    # Comma-separated flags like "-v, --verbose" or "--foo, --bar"
    return bool(
        re.match(r"^(?:--?[A-Za-z0-9?][\w\-]*)(?:\s*,\s*--?[A-Za-z0-9?][\w\-]*)+$", s)
    )


def is_secret_key_or_value(key: str, value: str = "") -> bool:
    """Return True if key or value appears to contain a secret/credential."""
    if key and SECRET_NAME_RE.search(key):
        return True
    if value:
        v = value.strip()
        if SECRET_VALUE_RE.match(v):
            return True
        if SECRET_NAME_RE.search(v) and ("=" in v or ":" in v):
            return True
    return False


def _normalize_single_chord(raw: str) -> str:
    """Normalize a single key chord (GTK, Qt, Emacs, or plain syntax)."""
    s = raw.strip().strip("\"'`")
    if not s:
        return ""

    # StandardKey.Foo
    m_std = re.match(r"^(?:StandardKey|QKeySequence)\.([A-Za-z0-9_]+)$", s)
    if m_std:
        return QT_STANDARD_KEYS.get(m_std.group(1), m_std.group(1))

    # Qt.Key_Foo
    m_qt = re.match(r"^Qt\.Key_([A-Za-z0-9_]+)$", s)
    if m_qt:
        name = m_qt.group(1)
        return QT_KEY_NAMES.get(name, name)

    # GDK_KEY_foo
    if s.startswith("GDK_KEY_"):
        s = s[len("GDK_KEY_") :]

    # GTK accelerator syntax: <Primary><Shift>t
    if "<" in s and ">" in s:
        mods: list[str] = []
        rest = s
        while True:
            m = re.match(r"^<([^>]+)>(.*)$", rest)
            if not m:
                break
            mod_raw = m.group(1).strip().lower()
            rest = m.group(2)
            mapped = MODIFIER_MAP.get(mod_raw)
            if mapped and mapped not in mods:
                mods.append(mapped)
        if mods and rest:
            key_part = _normalize_key_atom(rest)
            return "+".join([*mods, key_part]) if key_part else ""

    # Emacs/Vim angle syntax like <C-a>, <M-x>, <S-Tab>, <leader>ff
    m_vim = re.match(r"^<([CMSA])-([^>]+)>$", s)
    if m_vim:
        mod = MODIFIER_MAP.get(m_vim.group(1).lower(), m_vim.group(1))
        key_part = _normalize_key_atom(m_vim.group(2))
        return f"{mod}+{key_part}" if key_part else ""

    # Emacs C-x / M-x style
    m_emacs = re.match(r"^([CM])-([A-Za-z0-9/\[\]\\.,;'\-=])$", s)
    if m_emacs:
        mod = MODIFIER_MAP.get(m_emacs.group(1).lower(), m_emacs.group(1))
        key_part = _normalize_key_atom(m_emacs.group(2))
        return f"{mod}+{key_part}"

    # Caret notation: ^C, ^X
    m_caret = re.match(r"^\^([A-Za-z\[\]\\])$", s)
    if m_caret:
        return f"Ctrl+{m_caret.group(1).upper()}"

    # Plus-separated or pipe-separated chord: Ctrl+Shift+T or CTRL|SHIFT+T
    if "+" in s and not s.startswith("+") and len(s) > 1:
        # Handle trailing '+' as key (e.g. Ctrl++)
        trailing_plus = s.endswith("++")
        work = s[:-1] if trailing_plus else s
        parts = [p.strip() for p in re.split(r"[+|]", work) if p.strip()]
        if trailing_plus:
            parts.append("+")
        if len(parts) >= 2:
            norm_mods: list[str] = []
            for p in parts[:-1]:
                mapped = MODIFIER_MAP.get(p.lower())
                if mapped:
                    if mapped not in norm_mods:
                        norm_mods.append(mapped)
                else:
                    norm_mods.append(_normalize_key_atom(p))
            last = _normalize_key_atom(parts[-1])
            return "+".join(norm_mods + ([last] if last else []))

    return _normalize_key_atom(s)


def _normalize_key_atom(atom: str) -> str:
    s = atom.strip()
    if not s:
        return ""
    if s.startswith("Qt.Key_"):
        name = s[len("Qt.Key_") :]
        return QT_KEY_NAMES.get(name, name)
    if s.startswith("GDK_KEY_"):
        s = s[len("GDK_KEY_") :]
    low = s.lower()
    if low in SPECIAL_KEY_NAMES:
        return SPECIAL_KEY_NAMES[low]
    if re.match(r"^f([1-9]|1[0-2])$", low):
        return s.upper()
    if len(s) == 1 and s.isalpha():
        return s.upper()
    return s


def normalize_keys(keys: str) -> str:
    """Normalize a keybinding string (possibly multiple alternatives)."""
    s = keys.strip().strip("\"'")
    if not s or len(s) > 96:
        return ""
    if URL_RE.search(s) or s.startswith(("/", "~/", "./")):
        return ""
    if is_cli_flag(s):
        return ""

    # Multiple GTK accelerators separated by space, e.g. "<Primary>n <Primary>t"
    if "<" in s and ">" in s and " " in s:
        parts = [_normalize_single_chord(p) for p in s.split() if p.strip()]
        parts = [p for p in parts if p and not is_cli_flag(p)]
        return " / ".join(dict.fromkeys(parts))

    # Multiple KDE/Qt alternatives separated by ';'
    if ";" in s and len(s) > 1:
        parts = [_normalize_single_chord(p) for p in s.split(";") if p.strip()]
        parts = [p for p in parts if p and not is_cli_flag(p)]
        return " / ".join(dict.fromkeys(parts))

    # Multiple space-separated alternative chords (e.g. Foot: "Control+Insert Control+Shift+c XF86Copy").
    # Preserve key sequences like "g h" or "Ctrl+Space then c".
    compact_plus = re.sub(r"\s*\+\s*", "+", s)
    if " " in compact_plus and " then " not in compact_plus.lower():
        tokens = [t for t in compact_plus.split() if t]
        if len(tokens) >= 2 and any("+" in t or t.startswith("XF86") for t in tokens):
            parts = [_normalize_single_chord(t) for t in tokens]
            parts = [p for p in parts if p and not is_cli_flag(p)]
            if parts:
                return " / ".join(dict.fromkeys(parts))

    result = _normalize_single_chord(s)
    if not result or is_cli_flag(result):
        return ""
    return result


def _clean_label(text: str) -> str:
    """Clean UI labels (strip GTK _ / Qt & mnemonics and extra whitespace)."""
    s = text.strip().strip("\"'")
    if not s:
        return ""
    # Strip Qt/GTK mnemonic markers: &Open -> Open, _Save -> Save (keep && / __)
    s = re.sub(r"&(?!&|\s)", "", s).replace("&&", "&")
    if not re.search(r"[a-z0-9]_[a-z0-9]", s, re.IGNORECASE):
        s = re.sub(r"_(?!_|\s)", "", s).replace("__", "_")
    return re.sub(r"\s+", " ", s).strip()


def _identifier_to_label(ident: str) -> str:
    """Convert camelCase / snake_case / hyphen-case identifier into readable text."""
    s = ident.strip().strip("()")
    if not s:
        return ""
    # Drop common prefixes like action_, on_, cmd_, toggle
    s = re.sub(r"^(?:action[_\-]?|cmd[_\-]?|act\.)", "", s, flags=re.IGNORECASE)
    # Split camelCase
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
    s = re.sub(r"[_\-.:/]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:1].upper() + s[1:] if s else ""


def _make_binding(
    keys: str, action: str, source: str, kind: str
) -> dict[str, str] | None:
    if is_secret_key_or_value(keys, action) or is_secret_key_or_value(action, keys):
        return None
    norm_keys = normalize_keys(keys)
    clean_action = _clean_label(action)
    if not norm_keys or len(norm_keys) > 64:
        return None
    if is_cli_flag(norm_keys):
        return None
    if len(clean_action) > 160:
        clean_action = clean_action[:157].rstrip() + "..."
    return {
        "keys": norm_keys,
        "action": clean_action,
        "source": source,
        "kind": kind,
    }


def deduplicate_bindings(bindings: list[dict[str, str]]) -> list[dict[str, str]]:
    """Deduplicate bindings preserving order; prefer entries with non-empty actions."""
    seen: dict[tuple[str, str], int] = {}
    key_only_idx: dict[str, int] = {}
    result: list[dict[str, str]] = []

    for b in bindings:
        keys = b.get("keys", "").strip()
        action = b.get("action", "").strip()
        if not keys or is_cli_flag(keys) or is_secret_key_or_value(keys, action):
            continue
        k_low = keys.lower()
        a_low = action.lower()
        pair = (k_low, a_low)
        if pair in seen:
            continue
        # If we previously saw this exact key with an empty action, upgrade it
        if a_low and k_low in key_only_idx:
            idx = key_only_idx.pop(k_low)
            result[idx] = b
            seen[pair] = idx
            continue
        if not a_low and any(k == k_low for k, _ in seen):
            continue
        idx = len(result)
        result.append(b)
        seen[pair] = idx
        if not a_low:
            key_only_idx[k_low] = idx

    return result


# ---- Subprocess & file helpers ----------------------------------------------


def run_quietly(
    argv: list[str], timeout: int = SUBPROCESS_TIMEOUT, headless: bool = False
) -> str:
    """Run a command with a strict timeout, returning ANSI-stripped output."""
    env = {
        **os.environ,
        "TERM": "dumb",
        "NO_COLOR": "1",
        "MANWIDTH": "100",
        "MANPAGER": "cat",
        "PAGER": "cat",
    }
    if headless:
        env["DISPLAY"] = ""
        env["WAYLAND_DISPLAY"] = ""
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["DBUS_SESSION_BUS_ADDRESS"] = ""
    try:
        proc = subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            start_new_session=True,
            env=env,
        )
    except OSError:
        return ""
    try:
        out, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(OSError):
            os.killpg(proc.pid, 9)
        proc.communicate()
        return ""
    return ANSI_RE.sub("", out or "")


def _read_bounded_text(path: Path, max_bytes: int = MAX_FILE_BYTES) -> str:
    try:
        with path.open("rb") as f:
            raw = f.read(max_bytes)
        if b"\x00" in raw[:4096]:
            return ""
        return raw.decode("utf-8", errors="replace")
    except OSError:
        return ""


def _is_elf(path: Path) -> bool:
    try:
        with path.open("rb") as f:
            return f.read(4) == b"\x7fELF"
    except OSError:
        return False


# ---- Desktop entry parser ---------------------------------------------------


def parse_desktop_file(path: Path | str) -> dict[str, Any]:
    """Parse a .desktop file, extracting [Desktop Entry] and [Desktop Action *]."""
    p = Path(path)
    text = _read_bounded_text(p)
    if not text:
        return {}

    entry: dict[str, str] = {}
    actions: dict[str, dict[str, str]] = {}
    section = ""

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            if section.startswith("Desktop Action "):
                act_id = section[len("Desktop Action ") :].strip()
                actions.setdefault(act_id, {})
            continue
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip()
        # Skip localized keys like Name[fr]
        if "[" in k:
            continue
        if section == "Desktop Entry":
            entry.setdefault(k, v)
        elif section.startswith("Desktop Action "):
            act_id = section[len("Desktop Action ") :].strip()
            actions.setdefault(act_id, {}).setdefault(k, v)

    exec_line = entry.get("Exec", "")
    command = _command_from_exec(exec_line, entry.get("TryExec", ""))
    web_url = _webapp_url_from_desktop(entry)

    return {
        "path": str(p),
        "name": entry.get("Name", ""),
        "exec": exec_line,
        "try_exec": entry.get("TryExec", ""),
        "command": command,
        "wm_class": entry.get("StartupWMClass", ""),
        "terminal": entry.get("Terminal", "").lower() == "true",
        "url": web_url,
        "actions_list": [a for a in entry.get("Actions", "").split(";") if a],
        "actions": actions,
    }


def _command_from_exec(exec_line: str, try_exec: str = "") -> str:
    if exec_line:
        try:
            tokens = shlex.split(exec_line)
        except ValueError:
            tokens = exec_line.split()
        # Drop field codes (%u, %f, etc.) and env assignments
        filtered: list[str] = []
        for tok in tokens:
            if tok.startswith("%") and len(tok) == 2:
                continue
            if not filtered and "=" in tok and not tok.startswith("-"):
                continue
            filtered.append(tok)

        # Unwrap launch wrappers and terminal launchers
        idx = 0
        while idx < len(filtered):
            base = Path(filtered[idx]).name
            if base in LAUNCH_WRAPPERS:
                idx += 1
                # Skip wrapper flags
                while idx < len(filtered) and filtered[idx].startswith("-"):
                    idx += 1
                continue
            if base in TERMINAL_LAUNCHERS:
                # Look for -e / -- / command argument
                idx += 1
                while idx < len(filtered) and filtered[idx].startswith("-"):
                    if filtered[idx] in ("-e", "--"):
                        idx += 1
                        break
                    idx += 1
                continue
            if base in INTERPRETERS and idx + 1 < len(filtered):
                next_tok = filtered[idx + 1]
                if not next_tok.startswith("-"):
                    return Path(next_tok).name
            return base

    if try_exec:
        return Path(try_exec).name
    return ""


def _webapp_url_from_desktop(entry: dict[str, str]) -> str:
    if entry.get("URL"):
        return entry["URL"]
    exec_line = entry.get("Exec", "")
    m = re.search(r"--app=(https?://[^\s\"']+)", exec_line)
    if m:
        return m.group(1)
    if "webapp" in exec_line.lower():
        m2 = URL_RE.search(exec_line)
        if m2:
            return m2.group(0)
    return ""


def find_desktop_file(target: str) -> Path | None:
    """Locate a .desktop file matching a command, stem, or StartupWMClass."""
    cand = Path(target)
    if cand.is_file() and cand.suffix == ".desktop":
        return cand

    needle = target.lower().removesuffix(".desktop")
    for directory in APP_DIRS:
        if not directory.is_dir():
            continue
        direct = directory / f"{needle}.desktop"
        if direct.is_file():
            return direct

    # Secondary pass: match Exec basename or StartupWMClass
    for directory in APP_DIRS:
        if not directory.is_dir():
            continue
        try:
            entries = sorted(directory.glob("*.desktop"))
        except OSError:
            continue
        for p in entries:
            if needle in p.stem.lower():
                info = parse_desktop_file(p)
                if (
                    info.get("command", "").lower() == needle
                    or info.get("wm_class", "").lower() == needle
                    or p.stem.lower() == needle
                ):
                    return p
    return None


# ---- Arch package inspection ------------------------------------------------


def pacman_owner(path: str) -> str:
    if not path or not shutil.which("pacman"):
        return ""
    out = run_quietly(["pacman", "-Qoq", path], timeout=SUBPROCESS_TIMEOUT).strip()
    if out and "error:" not in out.lower() and "\n" not in out:
        return out
    return ""


def pacman_info(package: str) -> dict[str, str]:
    if not package or not shutil.which("pacman"):
        return {}
    out = run_quietly(["pacman", "-Qi", package], timeout=SUBPROCESS_TIMEOUT)
    if not out or "was not found" in out:
        return {}
    info: dict[str, str] = {"package": package}
    m_url = re.search(r"^URL\s*:\s*(\S+)", out, re.M)
    if m_url:
        info["homepage"] = m_url.group(1)
    return info


def pacman_files(package: str) -> list[str]:
    if not package or not shutil.which("pacman"):
        return []
    out = run_quietly(["pacman", "-Qlq", package], timeout=SUBPROCESS_TIMEOUT)
    if not out or "was not found" in out:
        return []
    return [
        line.strip()
        for line in out.splitlines()
        if line.strip() and not line.endswith("/")
    ]


# ---- Qt / QML extractor -----------------------------------------------------


def _iter_qml_blocks(text: str, type_name: str) -> list[tuple[str, str]]:
    """Find QML `TypeName { ... }` blocks with balanced braces."""
    blocks: list[tuple[str, str]] = []
    pattern = re.compile(rf"\b{re.escape(type_name)}\s*\{{")
    pos = 0
    while True:
        m = pattern.search(text, pos)
        if not m:
            break
        start = m.end()
        depth = 1
        i = start
        in_str = ""
        n = len(text)
        while i < n and depth > 0:
            ch = text[i]
            if in_str:
                if ch == "\\" and i + 1 < n:
                    i += 2
                    continue
                if ch == in_str:
                    in_str = ""
            else:
                if ch in ('"', "'"):
                    in_str = ch
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
            i += 1
        body = text[start : i - 1] if depth == 0 else text[start : start + 500]
        # Grab preceding comment line if any
        line_start = text.rfind("\n", 0, m.start())
        prev_start = text.rfind("\n", 0, max(0, line_start))
        prev_line = (
            text[prev_start + 1 : line_start].strip() if line_start != -1 else ""
        )
        blocks.append((prev_line, body))
        pos = i
    return blocks


def _extract_qml_action_hint(body: str, prev_line: str = "") -> str:
    m_text = re.search(
        r'\btext\s*:\s*(?:qsTr|qsTranslate|QT_TR_NOOP)?\s*\(?\s*["\']([^"\']+)["\']',
        body,
    )
    if m_text:
        return _clean_label(m_text.group(1))
    m_obj = re.search(r'\bobjectName\s*:\s*["\']([^"\']+)["\']', body)
    if m_obj:
        return _identifier_to_label(m_obj.group(1))
    m_act = re.search(
        r"\bon(?:Activated|Triggered)\s*:\s*(?:\{[^}]*?)?([A-Za-z_][A-Za-z0-9_.]*)\s*\(",
        body,
    )
    if m_act:
        fn = m_act.group(1).split(".")[-1]
        if fn not in ("if", "for", "while", "switch", "function", "console"):
            return _identifier_to_label(fn)
    m_id = re.search(r"\bid\s*:\s*([A-Za-z_][A-Za-z0-9_]*)", body)
    if m_id:
        return _identifier_to_label(m_id.group(1))
    if prev_line.startswith("//"):
        return prev_line.lstrip("/ ").strip()
    return ""


def _extract_qml_sequences(expr: str) -> list[str]:
    """Extract sequence strings or StandardKey.* references from a QML property value."""
    seqs: list[str] = []
    for m in re.finditer(r'["\']([^"\']+)["\']|\b(StandardKey\.[A-Za-z0-9_]+)\b', expr):
        val = m.group(1) or m.group(2)
        if val:
            seqs.append(val)
    return seqs


def extract_qml_bindings(text: str, source: str = "") -> list[dict[str, str]]:
    """Extract shortcuts from Qt/QML source text."""
    bindings: list[dict[str, str]] = []

    # 1. Shortcut { sequence: ...; sequences: [...] }
    for prev_line, body in _iter_qml_blocks(text, "Shortcut"):
        action = _extract_qml_action_hint(body, prev_line)
        for m in re.finditer(r"\bsequences?\s*:\s*([^\n;}]+)", body):
            for seq in _extract_qml_sequences(m.group(1)):
                b = _make_binding(seq, action, source, "qml")
                if b:
                    bindings.append(b)

    # 2. Action { shortcut: ...; text: ... }
    for prev_line, body in _iter_qml_blocks(text, "Action"):
        action = _extract_qml_action_hint(body, prev_line)
        for m in re.finditer(r"\bshortcut\s*:\s*([^\n;}]+)", body):
            for seq in _extract_qml_sequences(m.group(1)):
                b = _make_binding(seq, action, source, "qml")
                if b:
                    bindings.append(b)

    # 3. Keys.on<Name>Pressed: ...
    for m in re.finditer(
        r"\bKeys\.on([A-Z][A-Za-z0-9]+)Pressed\s*:\s*(?:\(([^)]*)\)\s*=>\s*)?(\{[^}]{0,300}\}|[^\n;]+)",
        text,
    ):
        key_name = m.group(1)
        handler = m.group(3)
        action = ""
        m_fn = re.search(r"\b([A-Za-z_][A-Za-z0-9_.]*)\s*\(", handler)
        if m_fn:
            fn = m_fn.group(1).split(".")[-1]
            if fn not in ("if", "for", "while", "switch", "console"):
                action = _identifier_to_label(fn)
        b = _make_binding(key_name, action, source, "qml")
        if b:
            bindings.append(b)

    # 4. Keys.onPressed: { ... Qt.Key_X ... }
    for m in re.finditer(r"\bKeys\.onPressed\s*:\s*(?:\([^)]*\)\s*=>\s*)?\{", text):
        # Extract balanced block
        start = m.end()
        depth = 1
        i = start
        n = len(text)
        while i < n and depth > 0:
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
            i += 1
        body = text[start : i - 1]
        for km in re.finditer(
            r"(?:event\.key\s*===?\s*|case\s+)Qt\.Key_([A-Za-z0-9_]+)", body
        ):
            key_atom = f"Qt.Key_{km.group(1)}"
            # Only check modifiers on the same condition line
            line_start = body.rfind("\n", 0, km.start()) + 1
            line_end = body.find("\n", km.end())
            if line_end == -1:
                line_end = len(body)
            cond_line = body[line_start:line_end]
            mods: list[str] = []
            for mod_qt, mod_lbl in (
                ("Qt.ControlModifier", "Ctrl"),
                ("Qt.ShiftModifier", "Shift"),
                ("Qt.AltModifier", "Alt"),
                ("Qt.MetaModifier", "Super"),
            ):
                if mod_qt in cond_line:
                    mods.append(mod_lbl)
            after = body[km.end() : min(len(body), km.end() + 200)]
            action = ""
            m_fn = re.search(r"\b([A-Za-z_][A-Za-z0-9_.]*)\s*\(", after)
            if m_fn:
                fn = m_fn.group(1).split(".")[-1]
                if fn not in ("if", "for", "while", "switch", "console", "accepted"):
                    action = _identifier_to_label(fn)
            chord = "+".join([*mods, key_atom]) if mods else key_atom
            b = _make_binding(chord, action, source, "qml")
            if b:
                bindings.append(b)

    return deduplicate_bindings(bindings)


# ---- Compiled Qt ELF binary extractor ---------------------------------------

ELF_QT_MARKERS = (
    b"QShortcut",
    b"QKeySequence",
    b"QAction",
    b"Qt6Core",
    b"Qt5Core",
    b"StandardKey",
)
ELF_CHORD_RE = re.compile(
    r"^(?:(?:Ctrl|Alt|Shift|Meta|Super)\+){1,3}"
    r"(?:[A-Za-z0-9]|F(?:[1-9]|1[0-2])|Esc|Escape|Enter|Return|Tab|Space|Backspace|"
    r"Delete|Insert|Home|End|PageUp|PageDown|Left|Right|Up|Down|Plus|Minus|[+\-=,./\[\];`\\])$"
)


def extract_elf_qt_bindings(data: bytes, source: str = "") -> list[dict[str, str]]:
    """Bounded scan of a compiled Qt ELF binary for embedded QML or Qt shortcuts."""
    if not data or not any(marker in data for marker in ELF_QT_MARKERS):
        return []

    bindings: list[dict[str, str]] = []

    # 1. Check for embedded QML snippets (e.g. compiled qrc resources)
    for m in re.finditer(rb"(?:Shortcut|Action)\s*\{[^\x00]{10,600}\}", data):
        snippet = m.group(0).decode("utf-8", errors="ignore")
        for b in extract_qml_bindings(snippet, source=source):
            b["kind"] = "qt-elf"
            bindings.append(b)
            if len(bindings) >= MAX_ELF_BINDINGS:
                return deduplicate_bindings(bindings)

    # 2. Scan printable ASCII strings for clean Qt chord strings and StandardKey.*
    strings = [
        m.group(0).decode("ascii", errors="ignore")
        for m in re.finditer(rb"[\x20-\x7e]{4,120}", data)
    ]
    for idx, s in enumerate(strings):
        if len(bindings) >= MAX_ELF_BINDINGS:
            break
        cand = s.strip()
        # Reject noise: format strings, C++ mangled symbols, paths, URLs
        if any(
            bad in cand for bad in ("%", "_Z", "://", "/", "\\", "()", "::", "<", ">")
        ):
            continue

        if (
            cand.startswith("StandardKey.")
            and cand.split(".", 1)[1] in QT_STANDARD_KEYS
        ):
            key_name = cand.split(".", 1)[1]
            b = _make_binding(cand, _identifier_to_label(key_name), source, "qt-elf")
            if b:
                bindings.append(b)
            continue

        if ELF_CHORD_RE.match(cand):
            # Look at immediate neighbor strings for a plausible human action label
            action = ""
            for offset in (-1, 1, -2, 2):
                ni = idx + offset
                if 0 <= ni < len(strings):
                    neighbor = strings[ni].strip()
                    if (
                        3 <= len(neighbor) <= 48
                        and re.match(r"^[&A-Z][A-Za-z0-9 &\-']+$", neighbor)
                        and not ELF_CHORD_RE.match(neighbor)
                        and not any(
                            tok in neighbor
                            for tok in (
                                "Ctrl+",
                                "Alt+",
                                "Shift+",
                                "Qt",
                                "QWidget",
                                "QAction",
                            )
                        )
                    ):
                        action = _clean_label(neighbor)
                        break
            b = _make_binding(cand, action, source, "qt-elf")
            if b:
                bindings.append(b)

    return deduplicate_bindings(bindings)


# ---- GTK / GNOME / Adwaita extractors ---------------------------------------


def _parse_xml_root(text: str) -> ET.Element | None:
    try:
        return ET.fromstring(text)
    except ET.ParseError:
        return None


def extract_gtk_ui_bindings(text: str, source: str = "") -> list[dict[str, str]]:
    """Extract shortcuts from GTK / Adwaita .ui XML files."""
    root = _parse_xml_root(text)
    if root is None:
        return []

    bindings: list[dict[str, str]] = []

    # 1. <object class="GtkShortcutsShortcut"> / AdwShortcutItem / GtkModelButton
    for obj in root.iter("object"):
        cls = obj.attrib.get("class", "")
        props: dict[str, str] = {}
        for prop in obj.findall("property"):
            pname = prop.attrib.get("name", "")
            if pname and prop.text:
                props[pname] = prop.text.strip()

        if cls in ("GtkShortcutsShortcut", "AdwShortcutItem", "GtkShortcutsItem"):
            accel = props.get("accelerator", "")
            title = props.get("title", "") or props.get("subtitle", "")
            if accel:
                b = _make_binding(accel, title, source, "gtk-ui")
                if b:
                    bindings.append(b)
        elif "accel" in props:
            label = (
                props.get("text")
                or props.get("label")
                or props.get("tooltip-text")
                or obj.attrib.get("id", "")
            )
            b = _make_binding(props["accel"], label, source, "gtk-ui")
            if b:
                bindings.append(b)

        # Glade/GTK3 <accelerator key="..." modifiers="..." signal="..."/>
        for acc_el in obj.findall("accelerator"):
            key_attr = acc_el.attrib.get("key", "")
            mod_attr = acc_el.attrib.get("modifiers", "")
            sig_attr = acc_el.attrib.get("signal", "")
            if key_attr:
                mods = [
                    MODIFIER_MAP[m.strip().lower()]
                    for m in re.split(r"[|\s]+", mod_attr)
                    if m.strip().lower() in MODIFIER_MAP
                ]
                chord = (
                    "+".join(dict.fromkeys(mods)) + "+" + key_attr if mods else key_attr
                )
                label = (
                    props.get("label")
                    or props.get("tooltip-text")
                    or _identifier_to_label(obj.attrib.get("id", ""))
                    or _identifier_to_label(sig_attr)
                )
                b = _make_binding(chord, label, source, "gtk-ui")
                if b:
                    bindings.append(b)

    # 2. <menu> <item> with <attribute name="accel"> + <attribute name="label">
    for item in root.iter("item"):
        attrs: dict[str, str] = {}
        for attr in item.findall("attribute"):
            aname = attr.attrib.get("name", "")
            if aname and attr.text:
                attrs[aname] = attr.text.strip()
        accel = attrs.get("accel", "")
        if accel:
            label = attrs.get("label") or _identifier_to_label(attrs.get("action", ""))
            b = _make_binding(accel, label, source, "gtk-ui")
            if b:
                bindings.append(b)

    return deduplicate_bindings(bindings)


def extract_gtk_accels_bindings(text: str, source: str = "") -> list[dict[str, str]]:
    """Extract shortcuts from GTK accels / menurc files."""
    bindings: list[dict[str, str]] = []
    # Prefer active (uncommented) bindings first, then commented defaults
    active_lines: list[tuple[str, str]] = []
    default_lines: list[tuple[str, str]] = []

    pat = re.compile(r'^\s*(;?)\s*\(\s*gtk_accel_path\s+"([^"]+)"\s+"([^"]*)"\s*\)')
    for line in text.splitlines():
        m = pat.match(line)
        if not m:
            continue
        is_commented = bool(m.group(1))
        accel_path = m.group(2)
        accel = m.group(3).strip()
        if not accel:
            continue
        action_seg = accel_path.rstrip("/").split("/")[-1]
        action = _identifier_to_label(action_seg)
        if is_commented:
            default_lines.append((accel, action))
        else:
            active_lines.append((accel, action))

    for accel, action in active_lines + default_lines:
        b = _make_binding(accel, action, source, "gtk-accels")
        if b:
            bindings.append(b)

    return deduplicate_bindings(bindings)


def extract_gresource_bindings(path: Path | str) -> list[dict[str, str]]:
    """Extract shortcuts from a .gresource bundle using the `gresource` CLI."""
    if not shutil.which("gresource"):
        return []
    p = Path(path)
    if not p.is_file():
        return []

    listing = run_quietly(["gresource", "list", str(p)], timeout=SUBPROCESS_TIMEOUT)
    if not listing:
        return []

    candidates = [
        line.strip()
        for line in listing.splitlines()
        if line.strip().endswith(".ui")
        or any(
            tok in line.lower() for tok in ("shortcut", "help-overlay", "menu", "accel")
        )
    ]
    # Prioritize shortcut/help-overlay files
    candidates.sort(
        key=lambda s: (
            0 if ("shortcut" in s.lower() or "help-overlay" in s.lower()) else 1,
            s,
        )
    )

    bindings: list[dict[str, str]] = []
    for entry in candidates[:MAX_GRESOURCE_ENTRIES]:
        xml_text = run_quietly(
            ["gresource", "extract", str(p), entry], timeout=SUBPROCESS_TIMEOUT
        )
        if xml_text and "<" in xml_text:
            src = f"{p}:{entry}"
            for b in extract_gtk_ui_bindings(xml_text, source=src):
                b["kind"] = "gresource"
                bindings.append(b)

    return deduplicate_bindings(bindings)


# ---- KDE / KXMLGUI extractors -----------------------------------------------


def extract_kxmlgui_bindings(text: str, source: str = "") -> list[dict[str, str]]:
    """Extract shortcuts from KDE KXMLGUI *ui.rc XML files."""
    root = _parse_xml_root(text)
    if root is None:
        return []

    bindings: list[dict[str, str]] = []
    for elem in root.iter():
        if elem.tag.lower() != "action":
            continue
        shortcut = elem.attrib.get("shortcut", "").strip()
        if not shortcut or shortcut.lower() == "none":
            continue
        name = elem.attrib.get("text") or _identifier_to_label(
            elem.attrib.get("name", "")
        )
        b = _make_binding(shortcut, name, source, "kxmlgui")
        if b:
            bindings.append(b)

    return deduplicate_bindings(bindings)


def extract_kde_rc_bindings(text: str, source: str = "") -> list[dict[str, str]]:
    """Extract [Shortcuts] / [Global Shortcuts] from KDE *rc INI files."""
    bindings: list[dict[str, str]] = []
    in_shortcuts = False

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("[") and line.endswith("]"):
            sec = line[1:-1].strip().lower()
            in_shortcuts = sec in ("shortcuts", "global shortcuts", "keybindings")
            continue
        if not in_shortcuts or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if not val or val.lower() in ("none", "default"):
            continue
        # kglobalshortcutsrc format: "Ctrl+Alt+T,Ctrl+Alt+T,Launch Terminal"
        parts = [p.strip() for p in val.split(",")]
        if len(parts) >= 3 and parts[2]:
            shortcut = parts[0] if parts[0].lower() != "none" else parts[1]
            action = parts[2]
        else:
            shortcut = val
            action = _identifier_to_label(key)
        if not shortcut or shortcut.lower() == "none":
            continue
        b = _make_binding(shortcut, action, source, "kde-rc")
        if b:
            bindings.append(b)

    return deduplicate_bindings(bindings)


# ---- Config file extractors (TOML, JSON, INI/conf, YAML, Lua) ---------------

KEY_SECTION_NAMES = {
    "keys",
    "keymap",
    "keymaps",
    "keybindings",
    "key_bindings",
    "key-bindings",
    "shortcuts",
    "bindings",
    "binds",
    "keyboard",
    "hotkeys",
    "controls",
    "manager",
}


def _extract_binding_from_obj(
    obj: dict[str, Any], source: str, kind: str
) -> list[dict[str, str]]:
    """Extract binding(s) from a structured dict (Alacritty, VS Code, Yazi, Zed, etc.)."""
    out: list[dict[str, str]] = []

    # Zed style: {"context": "...", "bindings": {"ctrl-k": "editor::DeleteLine"}}
    raw_bindings = obj.get("bindings")
    if isinstance(raw_bindings, dict):
        bindings_map = cast("dict[object, object]", raw_bindings)
        for k, v in bindings_map.items():
            if isinstance(v, str):
                b = _make_binding(str(k), _identifier_to_label(v), source, kind)
                if b:
                    out.append(b)
            elif isinstance(v, list) and v:
                v_list = cast("list[object]", v)
                b = _make_binding(
                    str(k), _identifier_to_label(str(v_list[0])), source, kind
                )
                if b:
                    out.append(b)

    # Yazi style: {"on": ["g", "h"], "run": "cd ~", "desc": "Go home"}
    if "on" in obj and ("run" in obj or "exec" in obj or "desc" in obj):
        on_val = obj["on"]
        if isinstance(on_val, list):
            on_list = cast("list[object]", on_val)
            keys = " ".join(str(x) for x in on_list)
        else:
            keys = str(on_val)
        action = str(obj.get("desc") or "").strip()
        if not action:
            raw_cmd = str(obj.get("run") or obj.get("exec") or "").strip()
            # Keep only the bare subcommand token; omit arguments that may contain secrets/URLs.
            first_tok = raw_cmd.split()[0] if raw_cmd else ""
            if first_tok and re.fullmatch(r"[A-Za-z0-9._:-]{1,32}", first_tok):
                action = _identifier_to_label(first_tok)
            elif raw_cmd:
                action = "Run configured command"
        b = _make_binding(keys, action, source, kind)
        if b:
            out.append(b)
        return out

    # Alacritty / VS Code / generic: {"key": "T", "mods": "Control|Shift", "action": "CreateNewWindow"}
    key_val = (
        obj.get("key") or obj.get("keys") or obj.get("shortcut") or obj.get("combo")
    )
    if isinstance(key_val, str) and key_val.strip():
        mods_val = obj.get("mods") or obj.get("modifiers") or ""
        if isinstance(mods_val, list):
            mods_list = cast("list[object]", mods_val)
            mods_str = "+".join(str(m) for m in mods_list)
        else:
            mods_str = str(mods_val)
        chord = f"{mods_str}+{key_val}" if mods_str else key_val
        action_val: object = (
            obj.get("description")
            or obj.get("desc")
            or obj.get("action")
            or obj.get("command")
            or ("Send configured text" if obj.get("chars") else "")
        )
        if isinstance(action_val, dict):
            action_map = cast("dict[str, object]", action_val)
            action_val = action_map.get("program") or action_map.get("name") or ""
        action_str = str(action_val)
        if action_str and not re.search(r"\s", action_str):
            action_str = _identifier_to_label(action_str)
        b = _make_binding(chord, action_str, source, kind)
        if b:
            out.append(b)

    return out


def _walk_structured_bindings(
    node: Any, source: str, kind: str, in_key_section: bool = False
) -> list[dict[str, str]]:
    """Recursively walk TOML/JSON data structures to extract keybindings."""
    out: list[dict[str, str]] = []
    if isinstance(node, list):
        node_list = cast("list[object]", node)
        for item in node_list:
            if isinstance(item, dict):
                item_dict = cast("dict[str, Any]", item)
                extracted = _extract_binding_from_obj(item_dict, source, kind)
                if extracted:
                    out.extend(extracted)
                else:
                    out.extend(
                        _walk_structured_bindings(
                            item_dict, source, kind, in_key_section
                        )
                    )
    elif isinstance(node, dict):
        node_dict = cast("dict[str, Any]", node)
        # Check if this dict itself is a binding object
        if in_key_section or any(
            k in node_dict for k in ("key", "shortcut", "on", "bindings")
        ):
            extracted = _extract_binding_from_obj(node_dict, source, kind)
            if extracted:
                out.extend(extracted)
                return out

        for k, v in node_dict.items():
            k_str = str(k)
            if is_secret_key_or_value(k_str, str(v) if isinstance(v, str) else ""):
                continue
            k_low = k_str.lower()
            child_in_sec = in_key_section or (k_low in KEY_SECTION_NAMES)
            if isinstance(v, (dict, list)):
                out.extend(_walk_structured_bindings(v, source, kind, child_in_sec))
            elif in_key_section and isinstance(v, str) and v.strip():
                # Decide whether key is the shortcut or action based on chord shape
                if _looks_like_key_chord(k_str) and not _looks_like_key_chord(v):
                    b = _make_binding(k_str, _identifier_to_label(v), source, kind)
                elif _looks_like_key_chord(v) and not _looks_like_key_chord(k_str):
                    b = _make_binding(v, _identifier_to_label(k_str), source, kind)
                else:
                    b = _make_binding(k_str, _identifier_to_label(v), source, kind)
                if b:
                    out.append(b)
    return out


def _looks_like_key_chord(s: str) -> bool:
    t = s.strip()
    if not t or len(t) > 80 or is_cli_flag(t):
        return False
    if " " in t and " then " not in t.lower():
        tokens = [tok for tok in t.split() if tok]
        if len(tokens) >= 2 and any(
            "+" in tok or tok.startswith("XF86") for tok in tokens
        ):
            return any(_looks_like_key_chord(tok) for tok in tokens)
    if len(t) > 40:
        return False
    if re.search(
        r"(?:Ctrl|Control|Alt|Shift|Super|Meta|Primary|Mod[14])[\+\-]", t, re.IGNORECASE
    ):
        return True
    if re.match(r"^(?:<[^>]+>)+.+$", t):
        return True
    if re.match(r"^[CM]-[A-Za-z0-9]$", t):
        return True
    if re.match(r"^F(?:[1-9]|1[0-2])$", t, re.IGNORECASE):
        return True
    return t.lower() in SPECIAL_KEY_NAMES


def extract_toml_bindings(text: str, source: str = "") -> list[dict[str, str]]:
    """Extract keybindings from a TOML config file."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return []
    return deduplicate_bindings(_walk_structured_bindings(data, source, "toml"))


def extract_json_bindings(text: str, source: str = "") -> list[dict[str, str]]:
    """Extract keybindings from a JSON / JSONC config file."""
    # Strip simple // comments and trailing commas for VS Code / Zed JSONC
    cleaned = re.sub(r"(?m)^\s*//.*$", "", text)
    cleaned = re.sub(r",(\s*[}\]])", r"\1", cleaned)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        return []
    return deduplicate_bindings(_walk_structured_bindings(data, source, "json"))


def extract_ini_conf_bindings(text: str, source: str = "") -> list[dict[str, str]]:
    """Extract keybindings from INI, .conf (Ghostty/Kitty/Foot/Sway/tmux), or simple YAML."""
    bindings: list[dict[str, str]] = []

    # 1. Check for KDE-style [Shortcuts] sections first
    if re.search(r"(?im)^\[(?:Global\s+)?Shortcuts\]", text):
        bindings.extend(extract_kde_rc_bindings(text, source=source))

    in_key_section = False
    yaml_key_section = False
    yaml_pending_key = ""

    for raw_line in text.splitlines():
        # Strip inline comments unless '#' is part of a key
        line = raw_line.strip()
        if not line or line.startswith(("#", ";")):
            continue

        # INI section header
        m_sec = re.match(r"^\[([^\]]+)\]$", line)
        if m_sec:
            sec_name = m_sec.group(1).strip().lower()
            in_key_section = any(
                tok in sec_name for tok in ("key", "bind", "shortcut", "hotkey")
            )
            yaml_key_section = False
            continue

        # Simple YAML top-level section header: "keybindings:" / "shortcuts:" / "keymap:"
        if not raw_line.startswith((" ", "\t")):
            m_yaml = re.match(r"^([A-Za-z0-9_\-]+)\s*:\s*$", line)
            if m_yaml:
                yaml_key_section = m_yaml.group(1).lower() in KEY_SECTION_NAMES
                yaml_pending_key = ""
                continue
            yaml_key_section = False

        # Ghostty style: keybind = ctrl+t=new_tab
        m_ghostty = re.match(r"^keybind\s*=\s*([^=]+)=(.+)$", line, re.IGNORECASE)
        if m_ghostty:
            b = _make_binding(
                m_ghostty.group(1),
                _identifier_to_label(m_ghostty.group(2)),
                source,
                "conf",
            )
            if b:
                bindings.append(b)
            continue

        # Hyprland style: bind = SUPER, Return, exec, foot
        m_hypr = re.match(
            r"^bind[a-z]*\s*=\s*([^,]*),\s*([^,]+),\s*(.+)$", line, re.IGNORECASE
        )
        if m_hypr:
            mods = m_hypr.group(1).strip().replace(" ", "+")
            key = m_hypr.group(2).strip()
            action = m_hypr.group(3).split("#", 1)[0].strip()
            chord = f"{mods}+{key}" if mods else key
            b = _make_binding(chord, _identifier_to_label(action), source, "conf")
            if b:
                bindings.append(b)
            continue

        # Kitty / sway / i3 / tmux / screen / mutt style:
        # map ctrl+shift+c copy_to_clipboard
        # bindsym $mod+Return exec foot
        # bind -n C-a select-pane -L
        m_cmd = re.match(
            r"^(?:map|bind|bind-key|bindsym|bindcode|shortcut|hotkey)\s+(?:-[A-Za-z0-9]+\s+)*(\S+)\s+(.+)$",
            line,
            re.IGNORECASE,
        )
        if m_cmd:
            keys_tok = m_cmd.group(1)
            action_tok = m_cmd.group(2).split("#", 1)[0].strip()
            if re.match(r"^send_text\b", action_tok, re.IGNORECASE):
                action_label = "Send configured text"
            else:
                action_label = _identifier_to_label(action_tok)
            if not is_cli_flag(keys_tok):
                b = _make_binding(keys_tok, action_label, source, "conf")
                if b:
                    bindings.append(b)
            continue

        # INI key=value inside a keybinding section (e.g. Foot [key-bindings]: copy = Control+Shift+c)
        if in_key_section and "=" in line:
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.split("#", 1)[0].strip()
            if is_secret_key_or_value(k, v) or not v or v.lower() == "none":
                continue
            if _looks_like_key_chord(v) and not _looks_like_key_chord(k):
                b = _make_binding(v, _identifier_to_label(k), source, "conf")
            else:
                b = _make_binding(k, _identifier_to_label(v), source, "conf")
            if b:
                bindings.append(b)
            continue

        # Simple YAML list/map inside keybinding section
        if yaml_key_section:
            m_yk = re.match(
                r"^-\s*(?:key|keys|shortcut)\s*:\s*(.+)$", line, re.IGNORECASE
            )
            if m_yk:
                yaml_pending_key = m_yk.group(1).strip().strip("\"'")
                continue
            m_ya = re.match(
                r"^(?:action|command|desc|description)\s*:\s*(.+)$", line, re.IGNORECASE
            )
            if m_ya and yaml_pending_key:
                b = _make_binding(
                    yaml_pending_key, m_ya.group(1).strip().strip("\"'"), source, "yaml"
                )
                if b:
                    bindings.append(b)
                yaml_pending_key = ""
                continue
            if ":" in line and not line.startswith("-"):
                k, v = line.split(":", 1)
                k = k.strip().strip("\"'")
                v = v.strip().strip("\"'")
                if k and v and not is_secret_key_or_value(k, v):
                    if _looks_like_key_chord(k) and not _looks_like_key_chord(v):
                        b = _make_binding(k, _identifier_to_label(v), source, "yaml")
                    elif _looks_like_key_chord(v):
                        b = _make_binding(v, _identifier_to_label(k), source, "yaml")
                    else:
                        b = None
                    if b:
                        bindings.append(b)

    return deduplicate_bindings(bindings)


def extract_lua_keymap_bindings(text: str, source: str = "") -> list[dict[str, str]]:
    """Statically extract keybindings from Lua config files (Neovim, WezTerm, AwesomeWM)."""
    bindings: list[dict[str, str]] = []

    # 1. vim.keymap.set("n", "<leader>ff", ..., { desc = "Find files" })
    for m in re.finditer(
        r'vim\.keymap\.set\s*\(\s*["\'{][^)]*?,\s*["\']([^"\']+)["\']\s*,\s*([^,\n]+)(?:,\s*\{([^}]*)\})?',
        text,
    ):
        lhs = m.group(1)
        rhs = m.group(2).strip().strip("\"'")
        opts = m.group(3) or ""
        m_desc = re.search(r'desc\s*=\s*["\']([^"\']+)["\']', opts)
        action = m_desc.group(1) if m_desc else _identifier_to_label(rhs)
        b = _make_binding(lhs, action, source, "lua")
        if b:
            bindings.append(b)

    # 2. WezTerm: { key = "t", mods = "CTRL|SHIFT", action = act.SpawnTab ... }
    for m in re.finditer(r"\{[^{}]{10,300}\}", text):
        block = m.group(0)
        m_key = re.search(r'\bkey\s*=\s*["\']([^"\']+)["\']', block)
        if not m_key:
            continue
        m_mods = re.search(r'\bmods\s*=\s*["\']([^"\']+)["\']', block)
        m_act = re.search(r"\baction\s*=\s*([^,}]+)", block)
        chord = f"{m_mods.group(1)}+{m_key.group(1)}" if m_mods else m_key.group(1)
        action = _identifier_to_label(m_act.group(1).strip()) if m_act else ""
        b = _make_binding(chord, action, source, "lua")
        if b:
            bindings.append(b)

    # 3. AwesomeWM: awful.key({ "Mod4", "Shift" }, "q", ..., { description = "quit" })
    for m in re.finditer(
        r'awful\.key\s*\(\s*\{([^}]*)\}\s*,\s*["\']([^"\']+)["\'][^)]*?description\s*=\s*["\']([^"\']+)["\']',
        text,
    ):
        mods = [
            x.strip().strip("\"'")
            for x in m.group(1).split(",")
            if x.strip().strip("\"'")
        ]
        chord = "+".join([*mods, m.group(2)])
        b = _make_binding(chord, m.group(3), source, "lua")
        if b:
            bindings.append(b)

    return deduplicate_bindings(bindings)


def extract_config_bindings(path: Path | str) -> list[dict[str, str]]:
    """Dispatch config file extraction based on extension and content."""
    p = Path(path)
    if not p.is_file() or SECRET_FILENAME_RE.search(p.name):
        return []
    text = _read_bounded_text(p)
    if not text:
        return []

    src = str(p)
    suffix = p.suffix.lower()
    name_low = p.name.lower()

    if suffix == ".qml":
        return extract_qml_bindings(text, source=src)
    if suffix == ".ui":
        return extract_gtk_ui_bindings(text, source=src)
    if name_low.endswith("ui.rc"):
        return extract_kxmlgui_bindings(text, source=src)
    if name_low in ("accels", "menurc") or "gtk_accel_path" in text:
        return extract_gtk_accels_bindings(text, source=src)
    if suffix == ".toml":
        return extract_toml_bindings(text, source=src)
    if suffix in (".json", ".jsonc"):
        return extract_json_bindings(text, source=src)
    if suffix == ".lua":
        return extract_lua_keymap_bindings(text, source=src)
    if name_low.endswith("rc") and re.search(
        r"(?im)^\[(?:Global\s+)?Shortcuts\]", text
    ):
        return extract_kde_rc_bindings(text, source=src)
    return extract_ini_conf_bindings(text, source=src)


# ---- Help, man page, and docs extraction ------------------------------------

KEYBINDING_SECTION_RE = re.compile(
    r"(?im)^(?:#{1,4}\s*)?(?:"
    r"KEY\s*BINDINGS?|KEYBOARD\s+SHORTCUTS?|SHORTCUTS?|HOTKEYS?|"
    r"INTERACTIVE\s+COMMANDS?|DEFAULT\s+KEYS?|KEYMAP|CONTROLS|NAVIGATION"
    r")\b.*$"
)

INTERACTIVE_CHORD_LINE_RE = re.compile(
    r"^\s*"
    r"(?:(?:Ctrl|Control|Alt|Shift|Super|Meta)[\+\-][A-Za-z0-9/\[\]\\.,;'\-+=?]+|"
    r"[CM]-[A-Za-z0-9]|"
    r"\^[A-Za-z]|"
    r"<(?:C|M|S|A)-[A-Za-z0-9]+>|"
    r"F(?:[1-9]|1[0-2])|"
    r"(?:Esc|Escape|Enter|Return|Tab|Space|Backspace|Delete|Home|End|PageUp|PageDown|Up|Down|Left|Right))"
    r"(?:\s*/\s*\S+)?\s{2,}(\S.{2,120})$"
)

MARKDOWN_TABLE_ROW_RE = re.compile(r"^\|\s*`?([^|`]{1,40})`?\s*\|\s*([^|]{2,120})\s*\|")


def has_keybinding_hints(text: str) -> bool:
    """Return True if text appears to document interactive keybindings."""
    if not text:
        return False
    if KEYBINDING_SECTION_RE.search(text):
        return True
    chord_hits = 0
    for line in text.splitlines()[:400]:
        if INTERACTIVE_CHORD_LINE_RE.match(line):
            chord_hits += 1
            if chord_hits >= 2:
                return True
    return False


def extract_keybinding_excerpt(text: str, max_chars: int = MAX_DOC_CHARS) -> str:
    """Return a bounded excerpt centered on keybinding sections if present."""
    if not text:
        return ""
    if len(text) <= max_chars:
        return text.strip()
    m = KEYBINDING_SECTION_RE.search(text)
    if m:
        start = max(0, m.start())
        return text[start : start + max_chars].strip()
    return text[:max_chars].strip()


def extract_help_or_man_bindings(
    text: str, source: str = "", kind: str = "manual"
) -> list[dict[str, str]]:
    """Extract interactive keybindings from --help, man pages, or docs, excluding CLI flags."""
    if not text:
        return []

    bindings: list[dict[str, str]] = []
    in_key_section = False
    in_options_section = False

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue

        # Detect section headers
        if KEYBINDING_SECTION_RE.match(stripped):
            in_key_section = True
            in_options_section = False
            continue
        if re.match(
            r"^(?:#{1,4}\s*)?(?:OPTIONS|FLAGS|ARGUMENTS|USAGE|SYNOPSIS|ENVIRONMENT|FILES|EXIT STATUS|AUTHOR|BUGS|SEE ALSO)\b",
            stripped,
            re.IGNORECASE,
        ):
            in_key_section = False
            in_options_section = True
            continue
        # All-caps man page section header
        if re.match(r"^[A-Z][A-Z0-9\s\-]{3,40}$", stripped) and not stripped.startswith(
            ("CTRL", "ALT", "SHIFT")
        ):
            in_key_section = bool(KEYBINDING_SECTION_RE.match(stripped))
            in_options_section = not in_key_section
            continue

        if in_options_section:
            continue

        # Markdown table row inside docs/README
        if stripped.startswith("|") and not re.match(r"^\|\s*[-:]+", stripped):
            m_tbl = MARKDOWN_TABLE_ROW_RE.match(stripped)
            if m_tbl:
                k_cell = m_tbl.group(1).strip()
                a_cell = m_tbl.group(2).strip()
                if k_cell.lower() not in (
                    "key",
                    "keys",
                    "shortcut",
                    "shortcuts",
                    "binding",
                    "command",
                ) and (
                    _looks_like_key_chord(k_cell)
                    or (
                        in_key_section and len(k_cell) <= 24 and not is_cli_flag(k_cell)
                    )
                ):
                    b = _make_binding(k_cell, a_cell, source, kind)
                    if b:
                        bindings.append(b)
            continue

        # Line with explicit chord + 2+ spaces + description
        m_chord = INTERACTIVE_CHORD_LINE_RE.match(line)
        if m_chord:
            key_part = line[: m_chord.start(1)].strip()
            desc_part = m_chord.group(1).strip()
            if not is_cli_flag(key_part):
                b = _make_binding(key_part, desc_part, source, kind)
                if b:
                    bindings.append(b)
            continue

        # Inside an explicit keybinding section, allow single-key rows like "  q       Quit"
        if in_key_section:
            m_row = re.match(r"^\s{1,8}(\S(?:\s*/\s*\S)?)\s{2,}(\S.{2,120})$", line)
            if m_row:
                key_part = m_row.group(1).strip()
                desc_part = m_row.group(2).strip()
                if not is_cli_flag(key_part) and len(key_part) <= 20:
                    b = _make_binding(key_part, desc_part, source, kind)
                    if b:
                        bindings.append(b)

    return deduplicate_bindings(bindings)


# ---- Config & doc discovery -------------------------------------------------

CONFIG_EXTENSIONS = {
    ".toml",
    ".json",
    ".jsonc",
    ".conf",
    ".ini",
    ".cfg",
    ".rc",
    ".yaml",
    ".yml",
    ".lua",
    ".keymap",
}
DOC_EXTENSIONS = {".md", ".txt", ".rst", ".adoc", ""}


def _discover_config_files(names: list[str]) -> list[Path]:
    """Find candidate config files for the app under ~/.config, /etc, /usr/share."""
    candidates: list[Path] = []
    seen: set[Path] = set()

    clean_names = [
        n for n in dict.fromkeys(n.lower() for n in names if n) if len(n) >= 2
    ]
    roots = [XDG_CONFIG_HOME, Path("/etc"), Path("/usr/share")]

    for root in roots:
        if not root.is_dir():
            continue
        try:
            root_resolved = root.resolve()
        except OSError:
            continue
        for name in clean_names:
            if not re.fullmatch(r"[A-Za-z0-9._-]+", name) or name in {".", ".."}:
                continue
            # Direct file matches like ~/.config/dolphinrc
            for direct in (
                root / f"{name}rc",
                root / f".{name}rc",
                root / f"{name}.conf",
                root / f"{name}.toml",
            ):
                try:
                    direct_resolved = direct.resolve()
                except OSError:
                    continue
                if (
                    direct_resolved.is_relative_to(root_resolved)
                    and direct_resolved.is_file()
                    and direct not in seen
                    and not SECRET_FILENAME_RE.search(direct.name)
                    and not SECRET_FILENAME_RE.search(direct_resolved.name)
                ):
                    seen.add(direct)
                    candidates.append(direct)

            app_dir = root / name
            if not app_dir.is_dir():
                continue
            try:
                app_dir_resolved = app_dir.resolve()
                if not app_dir_resolved.is_relative_to(root_resolved):
                    continue
                for walked, p in enumerate(app_dir.rglob("*"), 1):
                    if walked > 256 or len(candidates) >= MAX_CONFIG_FILES:
                        return candidates[:MAX_CONFIG_FILES]
                    try:
                        p_resolved = p.resolve()
                    except OSError:
                        continue
                    if (
                        not p_resolved.is_relative_to(app_dir_resolved)
                        or not p_resolved.is_file()
                        or p in seen
                    ):
                        continue
                    if SECRET_FILENAME_RE.search(p.name) or SECRET_FILENAME_RE.search(
                        p_resolved.name
                    ):
                        continue
                    if p.suffix.lower() in CONFIG_EXTENSIONS or p.name.lower() in (
                        "config",
                        "accels",
                        "menurc",
                        "keymap",
                        "keybindings",
                    ):
                        seen.add(p)
                        candidates.append(p)
            except OSError:
                continue

    return candidates[:MAX_CONFIG_FILES]


# ---- Main orchestrator: extract_app_evidence --------------------------------


def extract_app_evidence(app: dict[str, Any]) -> dict[str, Any]:
    """Deterministically gather local shortcut evidence for a Linux app.

    Accepts an app dict with optional keys:
      key, name, kind, command, binary, desktop, package, url, wmClass, pluginDir
    """
    sources_checked: list[str] = []
    bindings: list[dict[str, str]] = []
    docs: list[dict[str, str]] = []

    raw_key = str(app.get("key") or "")
    raw_name = str(app.get("name") or "")
    kind = str(app.get("kind") or "")
    command = str(app.get("command") or "")
    binary = str(app.get("binary") or "")
    desktop_path = str(app.get("desktop") or "")
    package = str(app.get("package") or "")
    homepage = str(app.get("url") or app.get("homepage") or "")

    if kind == "web":
        command = ""
    elif not command and raw_key:
        command = raw_key.split(":", 1)[-1]

    # 1. Desktop entry inspection
    desktop_info: dict[str, Any] = {}
    if desktop_path and Path(desktop_path).is_file():
        desktop_info = parse_desktop_file(desktop_path)
        sources_checked.append(f"desktop:{desktop_path}")
    elif command and kind != "web":
        found_desktop = find_desktop_file(command)
        if found_desktop:
            desktop_path = str(found_desktop)
            desktop_info = parse_desktop_file(found_desktop)
            sources_checked.append(f"desktop:{desktop_path}")

    if desktop_info:
        if not command and kind != "web" and desktop_info.get("command"):
            command = desktop_info["command"]
        if not homepage and desktop_info.get("url"):
            homepage = desktop_info["url"]

    if kind == "web":
        return {
            "package": package,
            "homepage": homepage,
            "command": "",
            "binary": "",
            "desktop": desktop_path,
            "bindings": [],
            "help": "",
            "manual": "",
            "docs": [],
            "sources_checked": list(dict.fromkeys(sources_checked)),
        }

    # 2. Binary resolution (never resolve bare command names from cwd)
    if not binary and command:
        if "/" in command and Path(command).is_file():
            binary = str(Path(command).resolve())
            command = Path(binary).name
        elif "/" not in command:
            resolved = shutil.which(command)
            if resolved:
                binary = resolved

    # 3. Arch package resolution (pacman -Qo / -Qi / -Ql)
    if not package:
        for probe in (binary, desktop_path):
            if probe:
                owner = pacman_owner(probe)
                if owner:
                    package = owner
                    sources_checked.append(f"pacman:-Qo:{probe}")
                    break

    if package:
        pkg_info = pacman_info(package)
        sources_checked.append(f"pacman:-Qi:{package}")
        if not homepage and pkg_info.get("homepage"):
            homepage = pkg_info["homepage"]

    # 4. Inspect package files from pacman -Ql
    found_qml_on_disk = False
    if package:
        pkg_files = pacman_files(package)
        if pkg_files:
            sources_checked.append(f"pacman:-Ql:{package}")
        qml_count = ui_count = gres_count = rc_count = 0
        for fpath_str in pkg_files:
            p = Path(fpath_str)
            low = fpath_str.lower()
            if low.endswith(".qml") and qml_count < MAX_PKG_FILES_PER_KIND:
                found_qml_on_disk = True
                qml_count += 1
                text = _read_bounded_text(p)
                if text:
                    bindings.extend(extract_qml_bindings(text, source=fpath_str))
            elif low.endswith(".ui") and ui_count < MAX_PKG_FILES_PER_KIND:
                ui_count += 1
                text = _read_bounded_text(p)
                if text:
                    bindings.extend(extract_gtk_ui_bindings(text, source=fpath_str))
            elif low.endswith(".gresource") and gres_count < 5:
                gres_count += 1
                sources_checked.append(f"gresource:{fpath_str}")
                bindings.extend(extract_gresource_bindings(p))
            elif low.endswith("ui.rc") and rc_count < MAX_PKG_FILES_PER_KIND:
                rc_count += 1
                text = _read_bounded_text(p)
                if text:
                    bindings.extend(extract_kxmlgui_bindings(text, source=fpath_str))
            elif (
                fpath_str.startswith(f"/usr/share/doc/{package}/")
                and len(docs) < MAX_DOCS
                and p.suffix.lower() in DOC_EXTENSIONS
                and not SECRET_FILENAME_RE.search(p.name)
            ):
                text = _read_bounded_text(p)
                if text and has_keybinding_hints(text):
                    excerpt = extract_keybinding_excerpt(text, max_chars=MAX_DOC_CHARS)
                    docs.append({"path": fpath_str, "text": excerpt})
                    sources_checked.append(f"doc:{fpath_str}")
                    bindings.extend(
                        extract_help_or_man_bindings(text, source=fpath_str, kind="doc")
                    )

    # 5. Plugin README (for Omarchy shell plugins)
    plugin_dir = app.get("pluginDir")
    if plugin_dir:
        for rname in ("README.md", "readme.md", "README"):
            rpath = Path(plugin_dir) / rname
            if rpath.is_file() and len(docs) < MAX_DOCS:
                text = _read_bounded_text(rpath)
                if text and has_keybinding_hints(text):
                    docs.append(
                        {
                            "path": str(rpath),
                            "text": extract_keybinding_excerpt(text, MAX_DOC_CHARS),
                        }
                    )
                    sources_checked.append(f"doc:{rpath}")
                    bindings.extend(
                        extract_help_or_man_bindings(
                            text, source=str(rpath), kind="doc"
                        )
                    )
                break

    # 6. Compiled Qt ELF fallback (only if no .qml on disk and binary is an ELF)
    if binary and not found_qml_on_disk:
        bin_path = Path(binary)
        if _is_elf(bin_path):
            try:
                size = bin_path.stat().st_size
                if size <= MAX_ELF_BYTES:
                    data = bin_path.read_bytes()
                    elf_bindings = extract_elf_qt_bindings(data, source=binary)
                    if elf_bindings:
                        sources_checked.append(f"elf-qt:{binary}")
                        bindings.extend(elf_bindings)
            except OSError:
                pass

    # 7. User & system config files
    search_names = [
        command,
        package,
        raw_name.lower().replace(" ", "-") if raw_name else "",
    ]
    for cfg_path in _discover_config_files(search_names):
        sources_checked.append(f"config:{cfg_path}")
        bindings.extend(extract_config_bindings(cfg_path))

    # 8. --help output (packaged or system ELF binaries only, non-GUI, headless env)
    help_text = ""
    is_trusted_system_bin = False
    resolved_bin: Path | None = None
    if binary:
        try:
            resolved_bin = Path(binary).resolve()
            is_trusted_system_bin = bool(pacman_owner(str(resolved_bin))) or any(
                resolved_bin.is_relative_to(root)
                for root in (
                    Path("/usr/bin"),
                    Path("/usr/sbin"),
                    Path("/bin"),
                    Path("/sbin"),
                )
            )
        except OSError:
            is_trusted_system_bin = False
            resolved_bin = None
    if (
        resolved_bin is not None
        and is_trusted_system_bin
        and kind != "gui"
        and kind != "web"
        and _is_elf(resolved_bin)
    ):
        sources_checked.append(f"help:{resolved_bin}")
        raw_help = run_quietly(
            [str(resolved_bin), "--help"], timeout=3, headless=True
        ).strip()
        if raw_help and has_keybinding_hints(raw_help):
            help_text = extract_keybinding_excerpt(raw_help, max_chars=MAX_HELP_CHARS)
            bindings.extend(
                extract_help_or_man_bindings(
                    raw_help, source=f"{command} --help", kind="help"
                )
            )

    # 9. Man page
    manual_text = ""
    if command and shutil.which("man"):
        sources_checked.append(f"man:{command}")
        raw_man = run_quietly(["man", command], timeout=SUBPROCESS_TIMEOUT).strip()
        if (
            raw_man
            and "No manual entry" not in raw_man
            and has_keybinding_hints(raw_man)
        ):
            manual_text = extract_keybinding_excerpt(
                raw_man, max_chars=MAX_MANUAL_CHARS
            )
            bindings.extend(
                extract_help_or_man_bindings(
                    raw_man, source=f"man:{command}", kind="manual"
                )
            )

    return {
        "package": package,
        "homepage": homepage,
        "command": command,
        "binary": binary,
        "desktop": desktop_path,
        "bindings": deduplicate_bindings(bindings),
        "help": help_text,
        "manual": manual_text,
        "docs": docs,
        "sources_checked": list(dict.fromkeys(sources_checked)),
    }


# ---- CLI entrypoint ---------------------------------------------------------


def _build_app_from_cli(args: argparse.Namespace) -> dict[str, Any]:
    target = str(args.target)
    app: dict[str, Any] = {}
    if args.kind:
        app["kind"] = args.kind
    if args.package:
        app["package"] = args.package
    if args.desktop:
        app["desktop"] = args.desktop

    p = Path(target)
    if "/" in target and p.is_file() and p.suffix == ".desktop":
        app["desktop"] = str(p)
    elif "/" in target and p.is_file():
        app["binary"] = str(p)
        app["command"] = p.name
    elif ":" in target and not target.startswith(("http://", "https://")):
        prefix, rest = target.split(":", 1)
        app["key"] = target
        app.setdefault("kind", "gui" if prefix == "app" else prefix)
        if prefix == "web":
            app["url"] = f"https://{rest}"
        else:
            app["command"] = rest
    elif target.startswith(("http://", "https://")):
        app["kind"] = app.get("kind") or "web"
        app["url"] = target
        if app["kind"] != "web":
            app["command"] = urlparse(target).hostname or ""
    else:
        app["command"] = target

    return app


def _format_human(evidence: dict[str, Any]) -> str:
    lines = [
        f"command:  {evidence['command'] or '-'}",
        f"binary:   {evidence['binary'] or '-'}",
        f"package:  {evidence['package'] or '-'}",
        f"homepage: {evidence['homepage'] or '-'}",
        f"desktop:  {evidence['desktop'] or '-'}",
        f"sources:  {len(evidence['sources_checked'])}",
        f"docs:     {len(evidence['docs'])}",
        f"bindings: {len(evidence['bindings'])}",
    ]
    lines.extend(
        f"  {b['keys']:<22} {b['action']}  [{b['kind']}]" for b in evidence["bindings"]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministic Linux keyboard shortcut extractor."
    )
    parser.add_argument(
        "target",
        help="Command name, binary path, .desktop path, or app key (e.g. tui:btop)",
    )
    parser.add_argument(
        "--kind",
        choices=["gui", "tui", "cli", "web", "shell"],
        default="",
        help="App kind hint",
    )
    parser.add_argument("--package", default="", help="Arch package name override")
    parser.add_argument("--desktop", default="", help="Path to .desktop file")
    parser.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output"
    )
    args = parser.parse_args(argv)

    app = _build_app_from_cli(args)
    evidence = extract_app_evidence(app)

    if args.as_json:
        print(json.dumps(evidence, indent=2, ensure_ascii=False))
    else:
        print(_format_human(evidence))
    return 0


if __name__ == "__main__":
    sys.exit(main())
