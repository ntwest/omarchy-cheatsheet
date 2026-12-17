#!/usr/bin/env python3
"""Keyboard shortcut library for the apps installed on an Omarchy desktop.

Keeps an inventory of every installed app (from .desktop entries, plus apps
first met as a focused window), looks up each app's shortcuts once with the
selected Omarchy coding agent CLI, and answers "what are the shortcuts for
the window I'm on?".

Commands (every command prints one line of JSON):
  current              shortcuts for the focused window (starts a lookup if needed)
  show <key>           shortcuts for one app key, e.g. web:x.com, tui:nvim, app:spotify
  lookup <key> [--force]
                       look an app up now (--force replaces an existing entry)
  sync [--no-lookup]   rescan installed apps and look up any without shortcuts
  list                 inventory with each app's lookup status

Data lives in $XDG_DATA_HOME/omarchy-cheatsheet/:
  apps.json            inventory
  shortcuts/<key>.json one file per app; set "source": "user" to stop it being replaced

Shortcut files in the plugin's library/ folder ship with the plugin. They win
over lookups, and are never looked up again; a local file marked "user" (in
omarchy-cheatsheet or legacy funcoder-app-shortcuts) still wins over them.
  config.json          agent, model, concurrency, ignore patterns
  lookup.log           lookup failures
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import fnmatch
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypedDict, cast
from urllib.parse import urlparse

import agent_lookup
from agent_lookup import (
    AGENT_ALIASES as AGENT_ALIASES,
)
from agent_lookup import (
    AGENT_HOME_ENV as AGENT_HOME_ENV,
)
from agent_lookup import (
    SCHEMA as SCHEMA,
)
from agent_lookup import (
    SCHEMA_ENFORCED_AGENTS as SCHEMA_ENFORCED_AGENTS,
)
from agent_lookup import (
    SUPPORTED_AGENTS as SUPPORTED_AGENTS,
)
from agent_lookup import (
    agent_env,
    build_agent_command,
    model_for_agent,
    normalize_agent_name,
    normalize_bindings,
    normalize_docs,
)
from agent_lookup import (
    extract_json_payload as extract_json_payload,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Generator

_normalize_bindings = normalize_bindings

HOME = Path.home()
_XDG_DATA_HOME = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local/share")
DATA = _XDG_DATA_HOME / "omarchy-cheatsheet"
APPS_FILE = DATA / "apps.json"
SHORTCUTS_DIR = DATA / "shortcuts"
LEGACY_SHORTCUTS_DIR = _XDG_DATA_HOME / "funcoder-app-shortcuts" / "shortcuts"
LOCKS_DIR = DATA / "locks"
CONFIG_FILE = DATA / "config.json"
LOG_FILE = DATA / "lookup.log"
PLUGIN_ROOT = Path(__file__).resolve().parent.parent
LIBRARY_DIR = PLUGIN_ROOT / "library"

DEFAULT_CONFIG: dict[str, Any] = {
    "agent": "auto",
    "agentPath": "",
    "model": "",
    "concurrency": 3,
    "timeoutSeconds": 180,
    "retryFailedHours": 24,
    "claudePath": "",
    # Matched against desktop file names (without .desktop), case-insensitive.
    "ignore": [
        "electron*",
        "avahi-discover",
        "bssh",
        "bvnc",
        "qv4l2",
        "qvidcap",
        "*url-handler*",
        "fcitx5-*",
        "org.freedesktop.*",
        "xdg-*",
        "cups",
        "foot-server",
        "footclient",
        "uuctl",
        "nm-connection-editor",
    ],
}

# Earlier directories win when the same desktop file name appears twice.
APP_DIRS = [
    HOME / ".local/share/applications",
    Path("/usr/local/share/applications"),
    Path("/usr/share/applications"),
    HOME / ".local/share/flatpak/exports/share/applications",
    Path("/var/lib/flatpak/exports/share/applications"),
]

TERMINALS = {
    "foot",
    "alacritty",
    "kitty",
    "ghostty",
    "wezterm-gui",
    "konsole",
    "gnome-terminal-",
    "xterm",
    "st",
}
TERMINAL_LAUNCHERS = {
    "xdg-terminal-exec",
    "omarchy-launch-tui",
    "omarchy-launch-or-focus-tui",
} | TERMINALS
SHELLS = {"bash", "zsh", "fish", "sh", "dash", "nu", "elvish", "xonsh"}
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
}
LAUNCH_WRAPPERS = {"uwsm", "uwsm-app", "setsid", "env", "app", "--", "nohup"}

# omarchy-launch-webapp opens Chromium-family browsers with --app=URL, whose
# windows get classes like chrome-x.com__-Default or
# chrome-teams.microsoft.com__v2_-Default.
# Every Omarchy shell plugin window (Spotify Vinyl, DevOps Board, ...) shares
# this class, so it can't tell them apart; the window title and the plugin that
# sets it do.
SHELL_CLASS = "org.quickshell"
SHELL_PLUGIN_DIRS = [
    Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config") / "omarchy/plugins",
    Path(os.environ.get("OMARCHY_PATH") or HOME / ".local/share/omarchy")
    / "shell/plugins",
]
WEB_CLASS = re.compile(
    r"^(?:chrome|chromium|brave|msedge|vivaldi|helium|opera)-([^_]+)__.*-[^-]+$"
)
URL_RE = re.compile(r"https?://[^\s\"'<>]+")


# ---- storage -------------------------------------------------------------------


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def age_hours(iso: str | None) -> float:
    if not iso:
        return float("inf")
    try:
        return (datetime.now(UTC) - datetime.fromisoformat(iso)).total_seconds() / 3600
    except (TypeError, ValueError):
        return float("inf")


def read_json(path: Path | str, default: Any = None) -> Any:
    try:
        with Path(path).open(encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(path: Path | str, value: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_name = ""
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
            encoding="utf-8",
        ) as f:
            tmp_name = f.name
            json.dump(value, f, indent=2, ensure_ascii=False)
            f.write("\n")
        Path(tmp_name).replace(path)
    except BaseException:
        if tmp_name:
            with contextlib.suppress(OSError):
                Path(tmp_name).unlink()
        raise


def load_config() -> dict[str, Any]:
    if not CONFIG_FILE.exists():
        write_json(CONFIG_FILE, DEFAULT_CONFIG)
    config: dict[str, Any] = dict(DEFAULT_CONFIG)
    loaded = read_json(CONFIG_FILE, {})
    if isinstance(loaded, dict):
        config.update(cast("dict[str, Any]", loaded))
    return config


@contextmanager
def file_lock(name: str, blocking: bool = True) -> Generator[bool]:
    """Yields True when the lock was taken; with blocking=False, False if another process holds it."""
    if not re.fullmatch(r"[A-Za-z0-9._-]+", name) or name in {".", ".."}:
        raise ValueError(f"Invalid lock name: {name!r}")
    LOCKS_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock_path = LOCKS_DIR / f"{name}.lock"
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(lock_path, flags, 0o600)
    with os.fdopen(fd, "r+", encoding="utf-8") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        except BlockingIOError:
            yield False
            return
        try:
            yield True
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


_seeding_apps = False


def load_apps(*, seed: bool = True) -> dict[str, dict[str, Any]]:
    global _seeding_apps
    if not APPS_FILE.exists():
        if not seed or _seeding_apps:
            return {}
        _seeding_apps = True
        try:
            try:
                config = load_config()
            except OSError:
                config = dict(DEFAULT_CONFIG)
            scanned = scan_desktop({}, config)
            with contextlib.suppress(OSError):
                save_apps(scanned)
            return scanned
        finally:
            _seeding_apps = False
    raw = read_json(APPS_FILE, {})
    if isinstance(raw, dict):
        apps = cast("dict[str, Any]", raw).get("apps")
        if isinstance(apps, dict):
            return cast("dict[str, dict[str, Any]]", apps)
    return {}


def save_apps(apps: dict[str, dict[str, Any]]) -> None:
    write_json(APPS_FILE, {"updatedAt": now_iso(), "apps": dict(sorted(apps.items()))})


def safe_name(key: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", key)


def shortcuts_path(key: str) -> Path:
    return SHORTCUTS_DIR / f"{safe_name(key)}.json"


def legacy_shortcuts_path(key: str) -> Path:
    return LEGACY_SHORTCUTS_DIR / f"{safe_name(key)}.json"


def bundled_path(key: str) -> Path:
    return LIBRARY_DIR / f"{safe_name(key)}.json"


def read_entry(key: str) -> dict[str, Any] | None:
    """The shortcut entry to show for key: user's own, else legacy user entry, else bundled, else lookup."""
    entry = read_json(shortcuts_path(key))
    if isinstance(entry, dict):
        entry_dict = cast("dict[str, Any]", entry)
        if entry_dict.get("source") == "user":
            return entry_dict
    else:
        entry_dict = None
    legacy = read_json(legacy_shortcuts_path(key))
    if isinstance(legacy, dict):
        legacy_dict = cast("dict[str, Any]", legacy)
        if legacy_dict.get("source") == "user":
            return legacy_dict
    bundled = read_json(bundled_path(key))
    if isinstance(bundled, dict):
        bundled_dict = cast("dict[str, Any]", bundled)
        if isinstance(bundled_dict.get("sections"), list):
            return {**bundled_dict, "key": key, "source": "bundled"}
    return entry_dict


def is_bundled(key: str) -> bool:
    return (read_entry(key) or {}).get("source") == "bundled"


def is_pending(key: str) -> bool:
    with file_lock(f"lookup-{safe_name(key)}", blocking=False) as taken:
        return not taken


def log(message: str) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(f"{now_iso()} {message}\n")


# ---- desktop entries -------------------------------------------------------------


def parse_desktop(path: Path) -> dict[str, str] | None:
    fields: dict[str, str] = {}
    in_entry = False
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return None
    for line in lines:
        line = line.strip()
        if line.startswith("["):
            in_entry = line == "[Desktop Entry]"
            continue
        if in_entry and "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            fields.setdefault(k.strip(), v.strip())
    return fields


def exec_argv(exec_line: str) -> list[str]:
    cleaned = re.sub(r"%[a-zA-Z]", "", exec_line)
    try:
        argv = shlex.split(cleaned)
    except ValueError:
        argv = cleaned.split()
    while argv and (
        Path(argv[0]).name in LAUNCH_WRAPPERS or re.match(r"^[A-Za-z_]+=", argv[0])
    ):
        argv = argv[1:]
    if len(argv) >= 3 and Path(argv[0]).name == "flatpak" and argv[1] == "run":
        argv = [a for a in argv[2:] if not a.startswith("-")]
    return argv


def host_of(url: str) -> str:
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def webapp_url(exec_line: str, argv: list[str]) -> str:
    match = URL_RE.search(exec_line)
    if match:
        return match.group(0)
    # omarchy-webapp-handler-* scripts build the URL themselves.
    if argv and Path(argv[0]).name.startswith("omarchy-webapp-handler-"):
        script = shutil.which(argv[0])
        if script:
            try:
                match = URL_RE.search(Path(script).read_text(errors="replace"))
            except OSError:
                match = None
            if match:
                return match.group(0)
    return ""


_INTERPRETER_INLINE_FLAGS = frozenset({"-c", "-e", "--eval", "-r", "-m"})


def program_name(argv: list[str]) -> str:
    if not argv:
        return ""
    base = Path(argv[0]).name
    if base in INTERPRETERS:
        # Inline interpreter invocations (e.g. `python3 -c "..."`, `node -e "..."`)
        # must keep the interpreter name rather than treating inline code as a program name.
        if any(a in _INTERPRETER_INLINE_FLAGS for a in argv[1:]):
            return base
        rest = [a for a in argv[1:] if not a.startswith("-")]
        if rest:
            candidate = Path(rest[0]).name
            if candidate and not re.search(r"[\s;'\"`()]", candidate):
                base = candidate
    if base in SHELLS and "-c" in argv:
        command = argv[argv.index("-c") + 1] if argv.index("-c") + 1 < len(argv) else ""
        words = exec_argv(re.split(r"[;&|]", command, maxsplit=1)[0])
        base = Path(words[0]).name if words else base
    return re.sub(r"\.(py|js|sh|AppImage)$", "", base)


def terminal_command(argv: list[str], terminal_flag: bool) -> str:
    """Program a terminal-style Exec line runs, or "" when it just opens a terminal."""
    launcher = Path(argv[0]).name if argv else ""
    if launcher in ("omarchy-launch-tui", "omarchy-launch-or-focus-tui"):
        rest = [a for a in argv[1:] if not a.startswith("--app-id")]
        return program_name(rest)
    if "-e" in argv and launcher in TERMINAL_LAUNCHERS:
        return program_name(argv[argv.index("-e") + 1 :])
    if terminal_flag and launcher not in TERMINAL_LAUNCHERS:
        return program_name(argv)
    return ""


def classify_desktop(stem: str, fields: dict[str, str]) -> dict[str, Any]:
    exec_line = fields.get("Exec", "")
    argv = exec_argv(exec_line)
    record: dict[str, Any] = {
        "name": fields.get("Name", stem),
        "desktop": stem,
        "exec": exec_line,
        "source": "desktop",
    }

    url = webapp_url(exec_line, argv)
    if url and host_of(url):
        host = host_of(url)
        return {
            **record,
            "key": f"web:{host}",
            "kind": "web",
            "url": url,
            "aliases": [],
        }

    command = terminal_command(argv, fields.get("Terminal", "").lower() == "true")
    if command:
        return {
            **record,
            "key": f"tui:{command}",
            "kind": "tui",
            "command": command,
            "aliases": [],
        }

    aliases = {
        stem.lower(),
        stem.split(".")[-1].lower(),
        fields.get("StartupWMClass", "").lower(),
    }
    if argv:
        aliases.add(program_name(argv).lower())
    aliases.discard("")
    return {
        **record,
        "key": f"app:{stem.lower()}",
        "kind": "gui",
        "aliases": sorted(aliases),
    }


def package_owner(path: Path | str) -> str:
    try:
        out = subprocess.run(
            ["pacman", "-Qqo", str(path)], capture_output=True, text=True, timeout=10
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return out.stdout.strip() if out.returncode == 0 else ""


def scan_desktop(
    existing: dict[str, dict[str, Any]], config: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    ignore = [str(p).lower() for p in config.get("ignore", [])]
    found: dict[str, dict[str, Any]] = {}
    seen: set[str] = set()
    for directory in APP_DIRS:
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.desktop")):
            stem = path.stem
            if stem in seen:
                continue
            seen.add(stem)
            fields = parse_desktop(path)
            if not fields or fields.get("Type", "Application") != "Application":
                continue
            if (
                fields.get("NoDisplay", "").lower() == "true"
                or fields.get("Hidden", "").lower() == "true"
            ):
                continue
            if any(fnmatch.fnmatch(stem.lower(), p) for p in ignore):
                continue
            record = classify_desktop(stem, fields)
            key = str(record["key"])
            if key in found:
                continue
            previous = existing.get(key, {})
            record["path"] = str(path)
            record["package"] = (
                previous.get("package") if previous.get("path") == str(path) else ""
            )
            record["firstSeen"] = previous.get("firstSeen") or now_iso()
            found[key] = record
    return found


# ---- focused window --------------------------------------------------------------


def _hyprland_socket_query(command: str, timeout: float = 1.0) -> str | None:
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR", "").strip()
    sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", "").strip()
    if not runtime_dir or not sig:
        return None
    sock_path = Path(runtime_dir) / "hypr" / sig / ".socket.sock"
    import socket

    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect(str(sock_path))
            sock.sendall(command.encode("utf-8"))
            chunks: list[bytes] = []
            while True:
                data = sock.recv(65536)
                if not data:
                    break
                chunks.append(data)
        return b"".join(chunks).decode("utf-8", "replace")
    except OSError:
        return None


def active_window() -> dict[str, Any] | None:
    raw = _hyprland_socket_query("j/activewindow")
    if raw is None:
        try:
            out = subprocess.run(
                ["hyprctl", "activewindow", "-j"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            raw = out.stdout
        except (OSError, subprocess.TimeoutExpired):
            return None
    try:
        window: object = json.loads(raw or "{}")
    except ValueError:
        return None
    if isinstance(window, dict):
        win_dict = cast("dict[str, Any]", window)
        if win_dict.get("class"):
            return win_dict
    return None


def proc_read(pid: int, name: str) -> str:
    try:
        return Path(f"/proc/{pid}/{name}").read_text(errors="replace")
    except OSError:
        return ""


def proc_state(pid: int) -> str | None:
    """Linux process state, or None when the process has exited."""
    raw = proc_read(pid, "stat")
    if ")" not in raw:
        return None
    fields = raw.rsplit(")", 1)[1].split()
    return fields[0] if fields else None


def proc_stat(pid: int) -> dict[str, int] | None:
    raw = proc_read(pid, "stat")
    if ")" not in raw:
        return None
    fields = raw.rsplit(")", 1)[1].split()
    # state ppid pgrp session tty_nr tpgid
    return {"pgrp": int(fields[2]), "tpgid": int(fields[5])}


def proc_argv(pid: int) -> list[str]:
    return [a for a in proc_read(pid, "cmdline").split("\0") if a]


def proc_children(pid: int) -> list[int]:
    out: list[int] = []
    for task in Path(f"/proc/{pid}/task").glob("*"):
        out.extend(int(c) for c in proc_read(pid, f"task/{task.name}/children").split())
    return out


def descendants(pid: int) -> list[int]:
    stack: list[int] = [pid]
    out: list[int] = []
    while stack:
        for child in proc_children(stack.pop()):
            out.append(child)
            stack.append(child)
    return out


def foreground_program(terminal_pid: int) -> str:
    """Program in the foreground of a terminal window, or "" when it's sitting at a shell prompt."""
    for child in proc_children(terminal_pid):
        stat = proc_stat(child)
        if not stat or stat["tpgid"] <= 0:
            continue
        leader = stat["tpgid"]
        argv = proc_argv(leader)
        if not argv:
            # The group leader exited; any member of the group will do.
            member = next(
                (
                    p
                    for p in descendants(child)
                    if (proc_stat(p) or {}).get("pgrp") == leader
                ),
                None,
            )
            argv = proc_argv(member) if member else []
        name = program_name(argv)
        return "" if not name or name in SHELLS else name
    return ""


def shell_plugin_for(title: str) -> tuple[Path, dict[str, Any]] | None:
    """Omarchy shell plugin whose window has this title: by manifest name, or a
    QML file that sets the title as a literal (title: "X" / windowTitle: "X")."""
    if not title:
        return None
    literal = re.compile(r'\b(?:title|windowTitle)\s*:\s*"' + re.escape(title) + '"')
    plugins: list[tuple[Path, dict[str, Any]]] = []
    for base in SHELL_PLUGIN_DIRS:
        for manifest in sorted(base.glob("*/manifest.json")):
            data: object = read_json(manifest)
            if isinstance(data, dict):
                data_dict = cast("dict[str, Any]", data)
                if data_dict.get("id"):
                    plugins.append((manifest.parent, data_dict))
    for folder, data in plugins:
        if str(data.get("name", "")).strip().lower() == title.lower():
            return folder, data
    for folder, data in plugins:
        for qml in folder.glob("*.qml"):
            try:
                if literal.search(qml.read_text(errors="replace")):
                    return folder, data
            except OSError:
                continue
    return None


def identify_shell_window(
    window: dict[str, Any], apps: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    title = str(window.get("title", "")).strip()
    found = shell_plugin_for(title)
    if found:
        folder, manifest = found
        key = f"shell:{manifest['id']}"
        app: dict[str, Any] = {
            "key": key,
            "kind": "shell",
            "name": str(manifest.get("name") or title),
            "plugin": manifest["id"],
            "pluginDir": str(folder),
        }
    else:
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "window"
        key = f"shell:{slug}"
        app = {"key": key, "kind": "shell", "name": title or "Omarchy shell window"}
    return {**apps[key], **app} if key in apps else app


# A multiplexer is the foreground program of its terminal window, and the app
# the user is really looking at runs inside one of its panes — under the
# multiplexer's own server, not under the window. It is not a descendant of the
# window's process, so it has to be asked for by name.
MULTIPLEXERS = {
    "herdr": ["herdr", "pane", "process-info"],
    "tmux": ["tmux", "display-message", "-p", "#{pane_current_command}"],
}
MAX_LAYERS = 3
# The pane may come from this terminal's client or from the server. Server
# selection is useful but can change when another client changes focus.
proven_herdr_pane_id = ""
herdr_pane_source = ""
herdr_multiple_clients = False
herdr_pane_env: dict[str, str] | None = None
HERDR_CALL_ENV_DROP = (
    "HERDR_ENV",
    "HERDR_PANE_ID",
    "HERDR_TAB_ID",
    "HERDR_WORKSPACE_ID",
    "HERDR_SOCKET_PATH",
    "HERDR_CLIENT_SOCKET_PATH",
    "HERDR_CONFIG_PATH",
    "HERDR_SESSION",
)
UNIX_SOCKET_LINE = re.compile(
    r"^\S+(?:\s+ESTAB)?\s+\d+\s+\d+\s+(.*?)\s+\d+\s+\*\s+\d+(?:\s+.*)?$"
)


class HerdrClient(TypedDict):
    pid: int
    session: str
    start: str
    config_home: str
    observer: bool
    executable: str


def herdr_call_env(config_home: str | None = None) -> dict[str, str]:
    env = os.environ.copy()
    for key in HERDR_CALL_ENV_DROP:
        env.pop(key, None)
    if config_home:
        env["XDG_CONFIG_HOME"] = config_home
    return env


def proc_start_ticks(pid: int) -> str | None:
    raw = proc_read(pid, "stat")
    if ")" not in raw:
        return None
    fields = raw.rsplit(")", 1)[1].split()
    return fields[19] if len(fields) >= 20 and fields[19].isdigit() else None


def herdr_child_pids(pid: int) -> list[int]:
    return [
        child
        for child in proc_children(pid)
        if proc_read(child, "comm").strip() == "herdr"
    ]


def proc_executable(pid: int) -> str:
    try:
        return str(Path(f"/proc/{pid}/exe").readlink())
    except OSError:
        return ""


def _trusted_herdr_executables() -> list[Path]:
    candidates: list[Path] = []
    which_herdr = shutil.which("herdr")
    for raw in (
        which_herdr,
        "/usr/bin/herdr",
        "/usr/local/bin/herdr",
        str(HOME / ".local" / "bin" / "herdr"),
    ):
        if not raw:
            continue
        try:
            resolved = Path(raw).resolve(strict=True)
        except OSError:
            continue
        if resolved.is_file() and resolved not in candidates:
            candidates.append(resolved)
    return candidates


def _is_trusted_herdr_exe(exe_resolved: Path, trusted_bins: list[Path]) -> bool:
    if exe_resolved in trusted_bins:
        return True
    return exe_resolved.name == "herdr" and any(
        exe_resolved.is_relative_to(root)
        for root in (Path("/usr/bin"), Path("/usr/local"), Path("/opt/herdr-local"))
    )


def herdr_client_identity(pid: int) -> HerdrClient | None:
    """Local Herdr client identity and the config root it uses."""
    argv = proc_argv(pid)
    if not argv:
        return None
    trusted_bins = _trusted_herdr_executables()
    if not trusted_bins:
        return None
    raw_exe = proc_executable(pid)
    trusted_executable = str(trusted_bins[0])
    if raw_exe:
        try:
            exe_resolved = Path(raw_exe).resolve(strict=True)
        except OSError:
            return None
        if not _is_trusted_herdr_exe(exe_resolved, trusted_bins):
            return None
        trusted_executable = str(exe_resolved)
    session, session_flag = "", False
    if len(argv) >= 4 and argv[1:3] == ["session", "attach"]:
        session, session_flag = argv[3], True
    for index, arg in enumerate(argv[1:], 1):
        if arg in {"--remote", "--no-session"} or arg.startswith("--remote="):
            return None
        if arg == "--session" and index + 1 < len(argv):
            session, session_flag = argv[index + 1], True
        elif arg.startswith("--session="):
            session, session_flag = arg.split("=", 1)[1], True
    runtime_dir = client_socket = ""
    for entry in proc_read(pid, "environ").split("\0"):
        key, separator, value = entry.partition("=")
        if not separator:
            continue
        if key == "HERDR_SOCKET_PATH" and value:
            return None
        if key == "HERDR_CLIENT_SOCKET_PATH" and value:
            client_socket = value
        elif key == "HERDR_SESSION" and value and not session_flag:
            session = value
        elif key == "XDG_RUNTIME_DIR" and value:
            runtime_dir = value
    if session_flag and not session:
        return None
    session = session or "default"
    if re.fullmatch(r"[A-Za-z0-9_-]+", session) is None:
        return None
    host_runtime_dir = os.environ.get("XDG_RUNTIME_DIR") or runtime_dir
    observer_dir = Path(host_runtime_dir) / "omarchy-cheatsheet" / "herdr-observer"
    observer = bool(
        client_socket
        and host_runtime_dir
        and Path(client_socket).parent == observer_dir
        and Path(client_socket).name.startswith("proxy-")
    )
    if client_socket and not observer:
        return None
    start = proc_start_ticks(pid)
    if start is None:
        return None
    host_config_home = os.environ.get("XDG_CONFIG_HOME") or str(HOME / ".config")
    return {
        "pid": pid,
        "session": session,
        "start": start,
        "config_home": host_config_home,
        "observer": observer,
        "executable": trusted_executable,
    }


def herdr_client_in_window(terminal_pid: int) -> HerdrClient | None:
    clients = herdr_child_pids(terminal_pid)
    if not clients:
        for child in proc_children(terminal_pid):
            clients += herdr_child_pids(child)
    return herdr_client_identity(clients[0]) if len(clients) == 1 else None


def herdr_client_socket(client: HerdrClient) -> Path:
    directory = Path(client["config_home"]) / "herdr"
    if client["session"] != "default":
        directory = directory / "sessions" / client["session"]
    return directory / "herdr-client.sock"


def herdr_client_connection_count(client: HerdrClient) -> int:
    try:
        result = subprocess.run(
            ["ss", "-xH", "state", "established"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return 0
    socket = str(herdr_client_socket(client))
    if result.returncode != 0:
        return 0
    return sum(
        match is not None and match.group(1) == socket
        for line in result.stdout.splitlines()
        for match in [UNIX_SOCKET_LINE.fullmatch(line)]
    )


def herdr_observer_pane(client: HerdrClient) -> str | None:
    if not client["observer"]:
        return None
    configured = os.environ.get("CHEATSHEET_HERDR_OBSERVER")
    observer = (
        Path(configured) if configured else PLUGIN_ROOT / "scripts" / "cheatsheet-herdr"
    )
    if not observer.is_file():
        return None
    try:
        result = subprocess.run(
            [
                str(observer),
                "--pane-for-pid",
                str(client["pid"]),
                "--start-ticks",
                client["start"],
            ],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        record: object = json.loads(result.stdout) if result.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
    pane = (
        cast("dict[str, object]", record).get("pane_id")
        if isinstance(record, dict)
        else None
    )
    return pane if isinstance(pane, str) and pane else None


def herdr_supports_client_get(client: HerdrClient) -> bool | None:
    try:
        result = subprocess.run(
            [client.get("executable", "herdr"), "api", "schema", "--json"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
            env=herdr_call_env(client["config_home"]),
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (
        '"client.get"' in result.stdout
        if result.returncode == 0 and result.stdout
        else None
    )


def herdr_client_pane(client: HerdrClient) -> str | None:
    try:
        result = subprocess.run(
            [
                client.get("executable", "herdr"),
                "--session",
                client["session"],
                "client",
                "info",
                "--pid",
                str(client["pid"]),
                "--start-time",
                client["start"],
            ],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
            env=herdr_call_env(client["config_home"]),
        )
        record: Any = json.loads(result.stdout) if result.returncode == 0 else None
        if not isinstance(record, dict):
            return None
        pane: object = cast("dict[str, Any]", record)["result"]["client"]["selection"][
            "pane_id"
        ]
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError):
        return None
    return pane if isinstance(pane, str) and pane else None


def session_focused_pane(client: HerdrClient) -> str | None:
    try:
        result = subprocess.run(
            [
                client.get("executable", "herdr"),
                "--session",
                client["session"],
                "api",
                "snapshot",
            ],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
            env=herdr_call_env(client["config_home"]),
        )
        record: Any = json.loads(result.stdout) if result.returncode == 0 else None
        if not isinstance(record, dict):
            return None
        pane: object = cast("dict[str, Any]", record)["result"]["snapshot"][
            "focused_pane_id"
        ]
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError):
        return None
    return pane if isinstance(pane, str) and pane else None


def pane_process_command(
    session: str, pane: str, executable: str = "herdr"
) -> list[str]:
    return [executable, "--session", session, "pane", "process-info", "--pane", pane]


def remember_herdr_pane(
    command: list[str],
    source: str,
    client: HerdrClient | None = None,
    multiple_clients: bool = False,
) -> list[str]:
    global \
        proven_herdr_pane_id, \
        herdr_pane_source, \
        herdr_multiple_clients, \
        herdr_pane_env
    proven_herdr_pane_id = command[-1]
    herdr_pane_source = source
    herdr_multiple_clients = multiple_clients
    herdr_pane_env = herdr_call_env(client["config_home"]) if client else None
    return command


def herdr_pane_command(window: dict[str, Any] | None) -> list[str] | None:
    """process-info for a client-specific pane, or its local server's best effort."""
    global \
        proven_herdr_pane_id, \
        herdr_pane_source, \
        herdr_multiple_clients, \
        herdr_pane_env
    proven_herdr_pane_id = ""
    herdr_pane_source = "unavailable"
    herdr_multiple_clients = False
    herdr_pane_env = None
    pid = (window or {}).get("pid") or 0
    address = (window or {}).get("address") or ""
    if (
        not isinstance(pid, int)
        or pid <= 0
        or not isinstance(address, str)
        or not address
    ):
        return None
    client = herdr_client_in_window(pid)
    helper = os.environ.get("HERDR_DESKTOP_PANE") or str(
        HOME / ".local/bin/herdr-desktop-pane"
    )
    proof: object
    try:
        out = subprocess.run(
            [helper, "--terminal-pid", str(pid), "--window", address],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        proof = json.loads(out.stdout) if out.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired, ValueError):
        proof = None
    if isinstance(proof, dict):
        proof_dict = cast("dict[str, object]", proof)
        session, pane = proof_dict.get("session"), proof_dict.get("pane_id")
        if isinstance(session, str) and isinstance(pane, str) and session and pane:
            executable = client.get("executable", "herdr") if client else "herdr"
            return remember_herdr_pane(
                pane_process_command(session, pane, executable), "exact", client
            )
    if client is None:
        return None
    pane_id = herdr_observer_pane(client)
    if pane_id:
        return remember_herdr_pane(
            pane_process_command(
                client["session"], pane_id, client.get("executable", "herdr")
            ),
            "exact",
            client,
        )
    if herdr_supports_client_get(client):
        pane_id = herdr_client_pane(client)
        if pane_id:
            return remember_herdr_pane(
                pane_process_command(
                    client["session"], pane_id, client.get("executable", "herdr")
                ),
                "exact",
                client,
            )
    pane_id = session_focused_pane(client)
    if not pane_id:
        return None
    return remember_herdr_pane(
        pane_process_command(
            client["session"], pane_id, client.get("executable", "herdr")
        ),
        "server",
        client,
        herdr_client_connection_count(client) > 1,
    )


def multiplexed_program(name: str, window: dict[str, Any] | None = None) -> str:
    """Program running in the focused pane of a multiplexer, or "" for a prompt."""
    command = herdr_pane_command(window) if name == "herdr" else MULTIPLEXERS.get(name)
    if not command:
        return ""
    try:
        run_env = (
            herdr_pane_env if name == "herdr" and herdr_pane_env is not None else None
        )
        if run_env is not None:
            out = subprocess.run(
                command, capture_output=True, text=True, timeout=5, env=run_env
            )
        else:
            out = subprocess.run(command, capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    text = (out.stdout or "").strip()
    if not text:
        return ""
    argv: list[str] = [text]
    if text.startswith("{"):
        # Herdr can report exited descendants before the live foreground
        # process. The process-group ID identifies the program the pane owns.
        try:
            info = json.loads(text)["result"]["process_info"]
            leader = info["foreground_process_group_id"]
            processes = info["foreground_processes"]
        except (ValueError, KeyError, TypeError):
            return ""
        if not isinstance(leader, int) or not isinstance(processes, list):
            return ""
        proc_list = cast("list[dict[str, Any]]", processes)
        leader_process = next(
            (process for process in proc_list if process.get("pid") == leader), None
        )
        if not leader_process:
            return ""
        if proc_state(leader) in ("Z", None):
            return ""
        raw_argv = leader_process.get("argv") or [leader_process.get("name", "")]
        argv = [str(a) for a in raw_argv if a]
    inner = program_name([a for a in argv if a])
    return "" if not inner or inner in SHELLS or inner in MULTIPLEXERS else inner


def terminal_app(
    window: dict[str, Any], apps: dict[str, dict[str, Any]]
) -> dict[str, Any] | None:
    """The terminal emulator hosting a focused terminal window, if any."""
    pid = int(window.get("pid") or 0)
    command = proc_read(pid, "comm").strip().lower() if pid else ""
    if command not in TERMINALS:
        return None
    key = f"app:{command}"
    return apps.get(key) or {
        "key": key,
        "kind": "gui",
        "name": command,
        "aliases": [command],
    }


def app_chain(
    window: dict[str, Any], apps: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    """Every app the focused window is showing, innermost first.

    Usually one. A terminal running a multiplexer shows its focused program,
    the multiplexer, and then the terminal emulator.
    """
    chain = [identify(window, apps)]
    while len(chain) < MAX_LAYERS:
        outer = chain[0]
        if outer.get("kind") != "tui":
            break
        inner = multiplexed_program(
            str(outer.get("command") or outer.get("name", "")), window
        )
        key = f"tui:{inner}" if inner else ""
        if not key or any(app["key"] == key for app in chain):
            break
        chain.insert(
            0,
            apps.get(key)
            or {"key": key, "kind": "tui", "name": inner, "command": inner},
        )
    terminal = terminal_app(window, apps)
    if terminal and not any(app["key"] == terminal["key"] for app in chain):
        chain.append(terminal)
    return chain


def identify(window: dict[str, Any], apps: dict[str, dict[str, Any]]) -> dict[str, Any]:
    cls = str(window.get("class", ""))
    if SHELL_CLASS in (cls.lower(), str(window.get("initialClass", "")).lower()):
        return identify_shell_window(window, apps)
    match = WEB_CLASS.match(cls)
    if match:
        host = match.group(1).lower()
        host = host[4:] if host.startswith("www.") else host
        key = f"web:{host}"
        return apps.get(key) or {
            "key": key,
            "kind": "web",
            "name": host,
            "url": f"https://{host}/",
        }

    pid = int(window.get("pid") or 0)
    comm = proc_read(pid, "comm").strip().lower() if pid else ""
    if comm in TERMINALS:
        program = foreground_program(pid)
        if program == "cheatsheet-herdr" and herdr_client_in_window(pid):
            program = "herdr"
        if program:
            key = f"tui:{program}"
            return apps.get(key) or {
                "key": key,
                "kind": "tui",
                "name": program,
                "command": program,
            }
        terminal = terminal_app(window, apps)
        if terminal:
            return terminal

    candidates = [cls.lower(), str(window.get("initialClass", "")).lower(), comm]
    for candidate in filter(None, candidates):
        key = f"app:{candidate}"
        if key in apps:
            return apps[key]
        for app in apps.values():
            if candidate in app.get("aliases", []):
                return app
    key = f"app:{cls.lower()}"
    return {"key": key, "kind": "gui", "name": cls, "aliases": [cls.lower()]}


def remember(app: dict[str, Any], window: dict[str, Any]) -> dict[str, Any]:
    """Adds an app first met as a window to the inventory so sync keeps it."""
    with file_lock("apps"):
        apps = load_apps(seed=False)
        key = str(app["key"])
        if key in apps:
            return apps[key]
        record: dict[str, Any] = {
            **app,
            "source": "window",
            "firstSeen": now_iso(),
            "windowClass": window.get("class", ""),
            "windowTitle": window.get("title", ""),
        }
        apps[key] = record
        save_apps(apps)
        return record


# ---- native keymaps ----------------------------------------------------------------
#
# Some programs can report their live keymaps, which beats any lookup: the
# answer includes the user's own config and plugins. The result is cached and
# rebuilt when the files it depends on change.

NVIM_SCRIPT = r"""
local result = { leader = vim.g.mapleader or "\\", groups = {}, maps = {} }
pcall(vim.api.nvim_exec_autocmds, "User", { pattern = "VeryLazy" })
pcall(function()
  local plugin = require("lazy.core.config").plugins["which-key.nvim"]
  local opts = require("lazy.core.plugin").values(plugin, "opts", false)
  local function walk(spec)
    if type(spec) ~= "table" then return end
    if type(spec[1]) == "string" and type(spec.group) == "string" then
      table.insert(result.groups, { lhs = spec[1], name = spec.group })
    end
    for _, child in ipairs(spec) do walk(child) end
  end
  walk(opts.spec)
end)
for _, mode in ipairs({ "n", "x", "o", "i", "t" }) do
  for _, map in ipairs(vim.api.nvim_get_keymap(mode)) do
    if map.desc and map.desc ~= "" then
      table.insert(result.maps, { mode = mode, lhs = map.lhs, desc = map.desc })
    end
  end
end
io.stdout:write("\n@@KEYMAPS@@" .. vim.json.encode(result) .. "@@END@@\n")
"""

VIM_KEY_NAMES = {
    "esc": "Esc",
    "cr": "Enter",
    "return": "Enter",
    "enter": "Enter",
    "tab": "Tab",
    "bs": "Backspace",
    "space": "Space",
    "lt": "<",
    "bslash": "\\",
    "bar": "|",
    "del": "Delete",
    "up": "Up",
    "down": "Down",
    "left": "Left",
    "right": "Right",
    "home": "Home",
    "end": "End",
    "pageup": "Page Up",
    "pagedown": "Page Down",
    "leader": "Leader",
    "localleader": "LocalLeader",
    "nop": "",
}
VIM_MODIFIERS = {"c": "Ctrl", "m": "Alt", "a": "Alt", "s": "Shift", "d": "Super"}
NVIM_MODE_TITLES = {
    "n": "Normal mode",
    "x": "Visual mode",
    "o": "Operator pending",
    "i": "Insert mode",
    "t": "Terminal mode",
}


def vim_tokens(lhs: str, leader: str = "") -> list[str]:
    """Splits a mapping into keys, e.g. ' <Tab>[' -> ['<leader>', '<tab>', '[']."""
    tokens: list[str] = []
    i = 0
    if leader and lhs.startswith(leader):
        tokens.append("<leader>")
        i = len(leader)
    while i < len(lhs):
        match = re.match(r"<[^<>\s]+>", lhs[i:])
        if match:
            # <Tab> and <tab> are the same key; keep modifier chords as written.
            token = match.group(0)
            tokens.append(token if "-" in token[1:-2] else token.lower())
            i += match.end()
        else:
            tokens.append(lhs[i])
            i += 1
    return tokens


def vim_key_label(token: str, leader: str = " ") -> str:
    if token == "<leader>":
        return "Space" if leader == " " else leader
    if token == " ":
        return "Space"
    if not (token.startswith("<") and token.endswith(">") and len(token) > 2):
        return token
    parts = token[1:-1].split("-")
    base, mods = parts[-1] or "-", parts[:-1]
    name = VIM_KEY_NAMES.get(base.lower())
    if name is None:
        name = (
            base.upper()
            if len(base) == 1 and mods and all(m.lower() == "c" for m in mods)
            else base
        )
        if re.fullmatch(r"[fF]\d+", base):
            name = base.upper()
    labels = [VIM_MODIFIERS.get(m.lower(), m) for m in mods]
    return " + ".join([*labels, name])


def nvim_action(desc: str) -> str:
    desc = desc.strip()
    match = re.fullmatch(r"vim\.lsp\.(?:buf\.|codelens\.)?(\w+)\(\)", desc)
    if match:
        return "LSP " + match.group(1).replace("_", " ")
    return desc[0].upper() + desc[1:] if desc else desc


def nvim_fingerprint() -> str:
    """Newest mtime across the nvim config and installed plugins."""
    newest = 0.0
    config = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config") / "nvim"
    data = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local/share") / "nvim"
    roots = [config, data / "lazy", data / "site/pack"]
    for root in roots:
        if not root.exists():
            continue
        newest = max(newest, root.stat().st_mtime)
        if root == config:
            for path in root.rglob("*"):
                with contextlib.suppress(OSError):
                    newest = max(newest, path.stat().st_mtime)
        else:
            for child in root.iterdir():
                with contextlib.suppress(OSError):
                    newest = max(newest, child.stat().st_mtime)
    return f"{newest:.0f}"


def nvim_keymaps() -> dict[str, Any]:
    nvim = shutil.which("nvim")
    if not nvim:
        raise RuntimeError("nvim not found")
    DATA.mkdir(parents=True, exist_ok=True, mode=0o700)
    script = DATA / "nvim-keymaps.lua"
    fd, tmp_name = tempfile.mkstemp(prefix=".nvim-keymaps-", suffix=".lua", dir=DATA)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(NVIM_SCRIPT)
        Path(tmp_name).replace(script)
    except BaseException:
        with contextlib.suppress(OSError):
            Path(tmp_name).unlink()
        raise
    proc = subprocess.run(
        [nvim, "--headless", "-S", str(script), "+qa!"],
        cwd=HOME,
        capture_output=True,
        text=True,
        timeout=12,
        stdin=subprocess.DEVNULL,
    )
    match = re.search(r"@@KEYMAPS@@(.*)@@END@@", proc.stdout, re.S)
    if not match:
        raise RuntimeError((proc.stderr or "nvim printed no keymaps").strip()[:300])
    data: dict[str, Any] = json.loads(match.group(1))
    leader = str(data.get("leader") or "\\")

    raw_groups: list[dict[str, str]] = data.get("groups", [])
    groups: list[tuple[list[str], str]] = sorted(
        (
            (
                vim_tokens(
                    g["lhs"].replace("<leader>", leader).replace("<Leader>", leader),
                    leader,
                ),
                g["name"],
            )
            for g in raw_groups
        ),
        key=lambda g: -len(g[0]),
    )
    sections: dict[str, list[dict[str, str]]] = {}
    seen: set[tuple[str, str]] = set()
    raw_maps: list[dict[str, str]] = data.get("maps", [])
    for item in raw_maps:
        lhs, desc, mode = (
            item.get("lhs", ""),
            item.get("desc", ""),
            item.get("mode", "n"),
        )
        if (
            not lhs
            or "<Plug>" in lhs
            or "<SNR>" in lhs
            or desc.startswith(":help")
            or desc == "which_key_ignore"
        ):
            continue
        # Insert-mode helpers (autopairs, snippets) describe themselves by key name.
        if mode in "it" and re.search(r"<[A-Za-z-]+>|action for .* pair", desc):
            continue
        tokens = vim_tokens(lhs, leader)
        keys = " ".join(filter(None, (vim_key_label(t, leader) for t in tokens)))
        action = nvim_action(desc)
        if (keys, action) in seen:
            continue
        seen.add((keys, action))
        group = next(
            (
                (prefix, name)
                for prefix, name in groups
                if mode in "nxo"
                and tokens[: len(prefix)] == prefix
                and len(tokens) > len(prefix)
            ),
            None,
        )
        if group:
            prefix, name = group
            name = "UI" if name.lower() == "ui" else name[0].upper() + name[1:]
            title = f"{name} ({' '.join(vim_key_label(t, leader) for t in prefix)})"
        elif tokens[0] == "<leader>":
            title = "Leader"
        else:
            title = NVIM_MODE_TITLES.get(mode, "Other")
        if mode != "n" and (group or tokens[0] == "<leader>"):
            action += f" ({NVIM_MODE_TITLES.get(mode, mode).split()[0].lower()})"
        sections.setdefault(title, []).append({"keys": keys, "action": action})

    leader_label = vim_key_label("<leader>", leader)
    grouped = [
        t for t in sections if t.endswith(")") and t not in NVIM_MODE_TITLES.values()
    ]
    ordered = [t for t in ("Normal mode", "Leader") if t in sections]
    ordered += sorted((t for t in grouped if f"({leader_label}" in t), key=str.lower)
    ordered += sorted(
        (t for t in grouped if f"({leader_label}" not in t), key=str.lower
    )
    ordered += [
        t for t in NVIM_MODE_TITLES.values() if t in sections and t not in ordered
    ]
    return {
        "name": "Neovim",
        "sections": [
            {
                "title": t,
                "shortcuts": sorted(
                    sections[t], key=lambda s: (s["keys"].lower(), s["keys"])
                ),
            }
            for t in ordered
        ],
    }


class NativeExtractor(TypedDict):
    source: str
    extract: Callable[[], dict[str, Any]]
    fingerprint: Callable[[], str]


NATIVE: dict[str, NativeExtractor] = {
    "tui:nvim": {
        "source": "nvim",
        "extract": nvim_keymaps,
        "fingerprint": nvim_fingerprint,
    },
}


def native_stale(key: str) -> bool:
    native = NATIVE.get(key)
    if not native:
        return False
    entry = read_entry(key) or {}
    if entry.get("source") == "user":
        return False
    return (
        entry.get("source") != native["source"]
        or entry.get("fingerprint") != native["fingerprint"]()
    )


def refresh_native(key: str) -> str:
    native = NATIVE[key]
    with file_lock(f"lookup-{safe_name(key)}"):
        fingerprint = native["fingerprint"]()
        try:
            result = native["extract"]()
        except subprocess.TimeoutExpired as error:
            msg = f"native extractor timed out after {error.timeout}s"
            log(f"{key}: {msg}")
            existing_sheet = read_json(shortcuts_path(key), {})
            if isinstance(existing_sheet, dict) and cast(
                "dict[str, Any]", existing_sheet
            ).get("sections"):
                preserved = dict(cast("dict[str, Any]", existing_sheet))
                preserved["fingerprint"] = fingerprint
                write_json(shortcuts_path(key), preserved)
                return "failed"
            write_json(
                shortcuts_path(key),
                {
                    "key": key,
                    "status": "failed",
                    "error": msg,
                    "source": native["source"],
                    "fingerprint": fingerprint,
                    "updatedAt": now_iso(),
                },
            )
            return "failed"
        except (RuntimeError, OSError, ValueError) as error:
            log(f"{key}: {error}")
            existing_sheet = read_json(shortcuts_path(key), {})
            if isinstance(existing_sheet, dict) and cast(
                "dict[str, Any]", existing_sheet
            ).get("sections"):
                preserved = dict(cast("dict[str, Any]", existing_sheet))
                preserved["fingerprint"] = fingerprint
                write_json(shortcuts_path(key), preserved)
                return "failed"
            write_json(
                shortcuts_path(key),
                {
                    "key": key,
                    "status": "failed",
                    "error": str(error),
                    "source": native["source"],
                    "fingerprint": fingerprint,
                    "updatedAt": now_iso(),
                },
            )
            return "failed"
        write_json(
            shortcuts_path(key),
            {
                "key": key,
                **result,
                "source": native["source"],
                "fingerprint": fingerprint,
                "updatedAt": now_iso(),
            },
        )
        return "ready"


# ---- local evidence for lookups ------------------------------------------------------

CONFIG_EXTENSIONS = {
    "",
    ".toml",
    ".yaml",
    ".yml",
    ".json",
    ".jsonc",
    ".conf",
    ".ini",
    ".kdl",
    ".lua",
    ".cfg",
    ".config",
    ".rc",
    ".vim",
}
CONFIG_SKIP = re.compile(
    r"history|log|cache|state|session|token|auth|credential|secret|cookie|\.lock$|\.pid$",
    re.I,
)
KEYBINDING_HINT = re.compile(r"key|bind|map|shortcut", re.I)
SECRET_LINE = re.compile(
    r"token|secret|passw|api[_-]?key|client[_-]?id|auth|cookie|bearer|private", re.I
)

# Config files are read only to learn which keys the user has bound. Their text
# never leaves this machine: a line-level redactor is no boundary for secrets,
# and raw config text is attacker-controlled input to hand a model. Instead each
# binding is parsed here into two strictly validated fields.
MAX_BINDING_FILES = 6
# A config that binds several keys per action (see SECTION_LIST) spends several
# rows on one binding, so this bounds prompt size rather than the action count.
MAX_BINDINGS_PER_FILE = 80
MAX_KEYS_CHARS = 40
MAX_ACTION_CHARS = 60
# One member of a chord: a named key, a punctuation key ("prefix+["), or the
# indexed range a config writes as a single binding ("prefix+1..9").
CHORD_PART = r"(?:[A-Za-z0-9_<>]{1,14}|[0-9]\.\.[0-9]|[\[\]\\;\',./`?!=])"
KEY_SPEC = re.compile(
    r"^(?:<[A-Za-z0-9_\-]{1,20}>"
    r"|[A-Za-z0-9]"
    r"|[Ff][0-9]{1,2}"
    r"|[A-Za-z0-9_]{1,14}(?:\s*[+\-]\s*" + CHORD_PART + r"){1,4})$"
)
MODIFIER = re.compile(r"(ctrl|control|alt|shift|super|meta|cmd|mod\d?|leader)", re.I)
# After modifiers, a config names the key itself: RETURN, SPACE, F5, XF86Copy.
KEY_NAME = re.compile(
    r"^(?:<[A-Za-z0-9_\-]{1,20}>|XF86[A-Za-z]{1,20}|[A-Za-z0-9_]{1,16}|[\-+.,;:'/\\\[\]`]) ?$"
)
MODIFIER_ONLY = re.compile(
    r"^(?:(?:ctrl|control|alt|shift|super|meta|cmd|mod\d?|leader)[\s+|\-]*)+$", re.I
)
ACTION_SPEC = re.compile(rf"^[A-Za-z0-9_\-.:/<> ]{{1,{MAX_ACTION_CHARS}}}$")
# A long unbroken alphanumeric run is what a key or token looks like, not an action.
OPAQUE_RUN = re.compile(r"[A-Za-z0-9+/=]{20,}")


def opaque(value: str) -> bool:
    """True when a token reads as a secret or blob rather than a binding.

    A long chord is not a blob: "ctrl+alt+shift+right" is twenty unbroken
    characters of the same alphabet base64 uses, so the run test alone drops it.
    """
    return bool(OPAQUE_RUN.search(value)) and not KEY_SPEC.match(value)


NOISE_WORD = re.compile(
    r"^(?:bind|bindings?|key|keys|keybind\w*|map|maps?|noremap|nnoremap|inoremap|vnoremap|"
    r"shortcut|shortcuts|mode|action|chars|command|true|false|null|none)$",
    re.I,
)
SECTION_HINT = re.compile(
    r"^[\s\[]*[A-Za-z0-9_.\]\[]*(?:key|bind|map|shortcut)[A-Za-z0-9_.\]\[]*\s*[:={\[]?\s*$",
    re.I,
)
TOML_FIELD = re.compile(
    r"^\s*(key|mods|action|chars|command)\s*[:=]\s*[\"\']([^\"\'\n]{1,60})[\"\']", re.I
)
TRAILING_CR = re.compile(r"<(?:cr|enter|return)>\s*$", re.I)
# Inside a keybinding section a plain "name: value" pair may read either way
# round: "ctrl-t: new-tab" or lazygit's "quit: 'q'".
SECTION_PAIR = re.compile(
    r"^[\"\']?([A-Za-z][A-Za-z0-9_\-]{0,40})[\"\']?\s*[:=]\s*"
    r"[\"\']?([^\"\'\s]{1,24})[\"\']?\s*,?$"
)
# One action may carry several keys: split_horizontal = ["prefix+h", "alt+enter"].
SECTION_LIST = re.compile(
    r"^[\"\']?([A-Za-z][A-Za-z0-9_\-]{0,40})[\"\']?\s*[:=]\s*\[([^\]]{1,200})\]\s*,?$"
)
LIST_ITEM = re.compile(r"[\"\']([^\"\'\n]{1,24})[\"\']")
MAX_KEYS_PER_ACTION = 4


def config_candidates(command: str) -> list[Path]:
    """Config files for a terminal program that are safe to open and look at."""
    if (
        not command
        or not re.fullmatch(r"[A-Za-z0-9._-]+", command)
        or command in {".", ".."}
    ):
        return []
    config_home = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config")
    try:
        config_root = config_home.resolve()
        home_root = HOME.resolve()
    except OSError:
        return []
    dir_candidates: list[Path] = []
    dir_resolved: Path | None = None
    directory = config_home / command
    if command == "herdr":
        # Herdr stores release notes and session state beside its keybinding config.
        dir_candidates.append(directory / "config.toml")
        with contextlib.suppress(OSError):
            dir_resolved = directory.resolve()
    elif directory.is_dir():
        try:
            resolved_dir = directory.resolve()
            if resolved_dir.is_relative_to(config_root):
                dir_resolved = resolved_dir
                for walked, p in enumerate(directory.rglob("*"), 1):
                    if walked > 256:
                        break
                    if p.is_file():
                        dir_candidates.append(p)
        except OSError:
            pass
    direct_candidates = [
        config_home / f"{command}.toml",
        config_home / f"{command}.conf",
        HOME / f".{command}rc",
        HOME / f".{command}.conf",
    ]
    found: list[Path] = []
    for path, allowed_root in [
        *[(p, dir_resolved) for p in dir_candidates],
        *[
            (p, config_root if p.parent == config_home else home_root)
            for p in direct_candidates
        ],
    ]:
        if len(found) >= MAX_BINDING_FILES:
            break
        if allowed_root is None:
            continue
        try:
            resolved = path.resolve()
            if not resolved.is_relative_to(allowed_root):
                continue
            if (
                not resolved.is_file()
                or resolved.stat().st_size > 64_000
                or path.suffix.lower() not in CONFIG_EXTENSIONS
                or CONFIG_SKIP.search(path.name)
                or CONFIG_SKIP.search(resolved.name)
            ):
                continue
        except OSError:
            continue
        found.append(path)
    return found


def clean_line(line: str) -> str:
    line = line.split("#", 1)[0].split("//", 1)[0].strip()
    # Whole-line comments in lua/ini styles are prose, not bindings.
    if line.startswith(("--", ";", '"')):
        return ""
    return line


def line_tokens(line: str) -> list[str]:
    tokens = [
        (a or b or c).strip()
        for a, b, c in re.findall(
            r'"([^"\n]{1,60})"|\'([^\'\n]{1,60})\'|([^\s,=:()\[\]{}]{1,60})', line
        )
    ]
    return [t for t in tokens if t and not OPAQUE_RUN.search(t)]


def tidy_action(parts: list[str]) -> str:
    action = TRAILING_CR.sub("", " ".join(parts).strip()).strip()
    return action[:MAX_ACTION_CHARS].strip()


def parse_binding(line: str) -> tuple[str, str] | None:
    """Pull a (keys, action) pair out of one config line, or nothing at all."""
    line = clean_line(line)
    if not line or SECRET_LINE.search(line):
        return None
    tokens = line_tokens(line)
    mods: list[str] = []
    keys = ""
    rest: list[str] = []
    for index, token in enumerate(tokens):
        if MODIFIER_ONLY.match(token) and not keys:
            mods.append(token.strip("+|- "))
            continue
        if NOISE_WORD.match(token):
            continue
        # Once modifiers are seen the next token is the key being bound, even
        # when it is spelled out ("SUPER, RETURN, exec, foot").
        is_key = bool(
            KEY_SPEC.match(token)
            and (MODIFIER.search(token) or len(token) <= 3 or token.startswith("<"))
        )
        if mods and KEY_NAME.match(token):
            is_key = True
        if is_key:
            keys = token
            rest = [
                t
                for t in tokens[index + 1 :]
                if not NOISE_WORD.match(t) and ACTION_SPEC.match(t)
            ]
            break
    if not keys:
        return None
    keys = " + ".join([*mods, keys])[:MAX_KEYS_CHARS] if mods else keys[:MAX_KEYS_CHARS]
    action = tidy_action(rest)
    if not action or not ACTION_SPEC.match(action):
        return None
    return keys, action


def parse_binding_file(text: str) -> list[tuple[str, str]]:
    """Every binding a config file declares, as validated (keys, action) fields."""
    pairs: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    block: dict[str, Any] = {}
    in_section = False

    def emit(keys: str, action: str) -> None:
        keys, action = keys.strip()[:MAX_KEYS_CHARS], tidy_action([action])
        joined = keys.replace(" + ", "+")
        if (
            not keys
            or not action
            or not ACTION_SPEC.match(action)
            or not (KEY_SPEC.match(joined) or KEY_NAME.match(joined))
        ):
            return
        if (keys, action) not in seen:
            seen.add((keys, action))
            pairs.append((keys, action))

    for raw in text.splitlines():
        if len(pairs) >= MAX_BINDINGS_PER_FILE:
            break
        line = clean_line(raw)
        if not line:
            continue
        if line.startswith("[") or SECTION_HINT.match(line):
            # A new table or a "keybindings:" style header starts a fresh block.
            if block.get("key") and block.get("action"):
                b_mods: list[str] = block.get("mods", [])
                emit(
                    " + ".join([*b_mods, str(block["key"])])
                    if b_mods
                    else str(block["key"]),
                    str(block["action"]),
                )
            block = {}
            in_section = bool(SECTION_HINT.match(line)) or bool(
                KEYBINDING_HINT.search(line)
            )
            continue
        if SECRET_LINE.search(line):
            continue
        field = TOML_FIELD.match(line)
        if field:
            name, value = field.group(1).lower(), field.group(2)
            if OPAQUE_RUN.search(value):
                continue
            if name == "key":
                block["key"] = value
            elif name == "mods":
                block["mods"] = [
                    m
                    for m in re.split(r"[|+,]", value)
                    if MODIFIER_ONLY.match(m.strip())
                ]
            elif name == "chars":
                block["action"] = "Send configured text"
            elif name in {"run", "exec", "command"}:
                first_tok = value.split()[0] if value.split() else ""
                block["action"] = (
                    first_tok
                    if first_tok and re.fullmatch(r"[A-Za-z0-9._:-]{1,32}", first_tok)
                    else "Run configured command"
                )
            else:
                block["action"] = value
            if block.get("key") and block.get("action"):
                emit(
                    " + ".join([*block.get("mods", []), str(block["key"])]),
                    str(block["action"]),
                )
                block = {}
            continue
        if in_section:
            listed = SECTION_LIST.match(line)
            if listed and not NOISE_WORD.match(listed.group(1)):
                for value in LIST_ITEM.findall(listed.group(2))[:MAX_KEYS_PER_ACTION]:
                    if not opaque(value) and KEY_SPEC.match(value):
                        emit(value, listed.group(1))
                continue
            mapping = SECTION_PAIR.match(line)
            if mapping:
                name, value = mapping.group(1), mapping.group(2)
                if opaque(value) or NOISE_WORD.match(name):
                    continue
                if KEY_SPEC.match(name) and MODIFIER.search(name):
                    emit(name, value)
                elif KEY_SPEC.match(value):
                    emit(value, name)
                continue
        if KEYBINDING_HINT.search(line) or in_section:
            pair = parse_binding(line)
            if pair and pair not in seen:
                seen.add(pair)
                pairs.append(pair)
    if block.get("key") and block.get("action") and len(pairs) < MAX_BINDINGS_PER_FILE:
        emit(
            " + ".join([*block.get("mods", []), str(block["key"])]),
            str(block["action"]),
        )
    return pairs[:MAX_BINDINGS_PER_FILE]


def config_bindings(command: str) -> list[tuple[str, list[tuple[str, str]]]]:
    """The user's own keybindings, as parsed fields only — never raw config text."""
    found: list[tuple[str, list[tuple[str, str]]]] = []
    for path in config_candidates(command):
        try:
            text = path.read_text(errors="strict")
        except (OSError, UnicodeDecodeError):
            continue
        if not KEYBINDING_HINT.search(text):
            continue
        pairs = parse_binding_file(text)
        if pairs:
            found.append((str(path).replace(str(HOME), "~"), pairs))
    return found


def config_fingerprint(command: str) -> str:
    out: list[str] = []
    for path in config_candidates(command):
        try:
            out.append(f"{path}:{path.stat().st_mtime:.0f}")
        except OSError:
            continue
    return ";".join(out)


def run_quietly(argv: list[str], timeout: int = 5) -> str:
    try:
        proc = subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            start_new_session=True,
            cwd=DATA,
            env={
                **os.environ,
                "TERM": "dumb",
                "NO_COLOR": "1",
                "MANWIDTH": "100",
                "MANPAGER": "cat",
                "PAGER": "cat",
            },
        )
    except OSError:
        return ""
    try:
        out, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, 9)
        proc.communicate()
        return ""
    return re.sub(r"\x1b\[[0-9;?]*[A-Za-z]|.\x08", "", out or "")


def package_info(path: Path | str | None) -> tuple[str, str]:
    package = package_owner(path) if path else ""
    if not package:
        return "", ""
    try:
        out = subprocess.run(
            ["pacman", "-Qi", package], capture_output=True, text=True, timeout=10
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        out = ""
    match = re.search(r"^URL\s*:\s*(\S+)", out, re.M)
    return package, match.group(1) if match else ""


def plugin_readme(app: dict[str, Any]) -> Path | None:
    folder = app.get("pluginDir")
    if not folder:
        return None
    for name in ("README.md", "readme.md", "README"):
        path = Path(folder) / name
        if path.is_file():
            return path
    return None


def shell_evidence(app: dict[str, Any]) -> dict[str, Any]:
    """The plugin's README, which is where Omarchy plugins document their keys."""
    path = plugin_readme(app)
    if not path:
        return {}
    try:
        return {
            "readme": path.read_text(errors="replace")[:15000],
            "readmePath": str(path),
        }
    except OSError:
        return {}


def app_command(app: dict[str, Any]) -> str:
    """Best-effort executable/config name for a TUI or GUI app."""
    if app.get("command"):
        return str(app["command"])
    if app.get("exec"):
        name = program_name(exec_argv(str(app["exec"])))
        if name:
            return name
    return str(app["key"]).split(":", 1)[-1]


def local_evidence(app: dict[str, Any]) -> dict[str, Any]:
    """Help text, man page, homepage and config files for a local program."""
    kind = app.get("kind")
    if kind == "shell":
        return shell_evidence(app)
    if kind == "web":
        return {}
    command = app_command(app)
    binary = shutil.which(command) if command else None
    if not binary:
        bindings = config_bindings(command) if command else []
        return {"command": command, "bindings": bindings} if bindings else {}
    package, homepage = package_info(binary)
    evidence: dict[str, Any] = {
        "command": command,
        "package": app.get("package") or package,
        "homepage": homepage,
    }
    # Scripts get no --help: many ignore it and just run.
    # Only probe --help on packaged or system-installed ELF binaries.
    try:
        resolved_bin = Path(binary).resolve()
        with resolved_bin.open("rb") as f:
            is_elf = f.read(4) == b"\x7fELF"
        is_trusted_system_bin = bool(package) or any(
            resolved_bin.is_relative_to(root)
            for root in (
                Path("/usr/bin"),
                Path("/usr/sbin"),
                Path("/bin"),
                Path("/sbin"),
            )
        )
    except OSError:
        is_elf = False
        is_trusted_system_bin = False
    if is_elf and is_trusted_system_bin and kind != "gui":
        headless_env = {
            k: v
            for k, v in os.environ.items()
            if k not in {"DISPLAY", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS"}
        }
        try:
            proc = subprocess.run(
                [binary, "--help"],
                capture_output=True,
                text=True,
                timeout=3,
                stdin=subprocess.DEVNULL,
                env=headless_env,
            )
            evidence["help"] = (proc.stdout or proc.stderr or "").strip()[:6000]
        except (OSError, subprocess.SubprocessError):
            pass
    manual = run_quietly(["man", command], timeout=10).strip()
    if manual and "No manual entry" not in manual:
        evidence["manual"] = manual[:15000]
    evidence["bindings"] = config_bindings(command)
    return evidence


def _extract_extra_evidence(app: dict[str, Any]) -> dict[str, Any]:
    """Lazily call optional sibling shortcut_extractor.extract_app_evidence(app)."""
    extractor: Any = None
    try:
        import shortcut_extractor as extractor
    except ImportError:
        path = Path(__file__).resolve().parent / "shortcut_extractor.py"
        if path.is_file():
            try:
                import importlib.util

                spec = importlib.util.spec_from_file_location(
                    "shortcut_extractor", path
                )
                if spec and spec.loader:
                    mod = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                    extractor = mod
            except Exception:
                return {}
    if extractor is None or not hasattr(extractor, "extract_app_evidence"):
        return {}
    try:
        result: object = extractor.extract_app_evidence(app)
        return cast("dict[str, Any]", result) if isinstance(result, dict) else {}
    except Exception:
        return {}


def has_local_evidence(evidence: dict[str, Any] | None) -> bool:
    """True when local evidence carries at least one non-empty shortcut signal."""
    if not isinstance(evidence, dict):
        return False
    return bool(
        str(evidence.get("readme") or "").strip()
        or str(evidence.get("help") or "").strip()
        or str(evidence.get("manual") or "").strip()
        or normalize_docs(evidence.get("docs"))
        or normalize_bindings(evidence.get("bindings"))
    )


def collect_evidence(app: dict[str, Any]) -> dict[str, Any]:
    """Gather deterministic local evidence, merging optional shortcut_extractor output."""
    evidence: dict[str, Any] = dict(local_evidence(app) or {})
    extra = _extract_extra_evidence(app)
    if not extra:
        return evidence
    for field in (
        "command",
        "package",
        "homepage",
        "readme",
        "readmePath",
        "help",
        "manual",
    ):
        if extra.get(field) and not evidence.get(field):
            evidence[field] = extra[field]
    existing_bindings = normalize_bindings(evidence.get("bindings"))
    extra_bindings = normalize_bindings(extra.get("bindings"))
    if existing_bindings or extra_bindings:
        merged_bindings = list(existing_bindings)
        seen_paths = {path for path, _ in merged_bindings}
        for path, pairs in extra_bindings:
            if path in seen_paths:
                for i, (epath, epairs) in enumerate(merged_bindings):
                    if epath == path:
                        combined = list(epairs)
                        seen_pairs = set(epairs)
                        for pair in pairs:
                            if pair not in seen_pairs:
                                seen_pairs.add(pair)
                                combined.append(pair)
                        merged_bindings[i] = (epath, combined)
                        break
            else:
                seen_paths.add(path)
                merged_bindings.append((path, pairs))
        evidence["bindings"] = merged_bindings
    docs = normalize_docs(evidence.get("docs")) + normalize_docs(extra.get("docs"))
    if docs:
        evidence["docs"] = docs
    return evidence


# ---- lookups ---------------------------------------------------------------------


def default_system_agent() -> str:
    return agent_lookup.default_system_agent(home=HOME)


def find_agent_binary(agent: str, config: dict[str, Any] | None = None) -> str:
    return agent_lookup.find_agent_binary(agent, config, home=HOME)


def find_claude(config: dict[str, Any] | None) -> str:
    return find_agent_binary("claude", config)


def resolve_agent(config: dict[str, Any] | None) -> tuple[str, str]:
    return agent_lookup.resolve_agent(
        config,
        home=HOME,
        get_default_agent=default_system_agent,
        find_binary=find_agent_binary,
    )


def prompt_for(
    app: dict[str, Any],
    evidence: dict[str, Any] | None = None,
    web: bool = False,
    json_only: bool = False,
) -> str:
    return agent_lookup.prompt_for(
        app,
        evidence=evidence,
        web=web,
        json_only=json_only,
        home=HOME,
        command_for_app=app_command,
    )


def run_agent(
    app: dict[str, Any],
    config: dict[str, Any],
    evidence: dict[str, Any] | None = None,
    web: bool = False,
) -> dict[str, Any]:
    return agent_lookup.run_agent(
        app,
        config,
        evidence=evidence,
        web=web,
        data_dir=DATA,
        home=HOME,
        write_json_fn=write_json,
        resolve_agent_fn=resolve_agent,
        prompt_for_fn=prompt_for,
        build_command_fn=build_agent_command,
        agent_env_fn=agent_env,
        default_timeout=int(DEFAULT_CONFIG["timeoutSeconds"]),
    )


def run_claude(
    app: dict[str, Any],
    config: dict[str, Any],
    evidence: dict[str, Any] | None = None,
    web: bool = False,
) -> dict[str, Any]:
    return run_agent(app, {**config, "agent": "claude"}, evidence, web)


def is_researched(app: dict[str, Any]) -> bool:
    return app["key"] not in NATIVE


def app_fingerprint(app: dict[str, Any]) -> str:
    kind = app.get("kind")
    if kind == "shell":
        path = plugin_readme(app)
        try:
            return f"{path}:{path.stat().st_mtime:.0f}" if path else ""
        except OSError:
            return ""
    if kind == "web":
        return ""
    return config_fingerprint(app_command(app))


def needs_lookup(
    key: str, config: dict[str, Any], app: dict[str, Any] | None = None
) -> bool:
    entry = read_entry(key)
    if key in NATIVE:
        return native_stale(key)
    if not entry:
        return True
    if entry.get("source") in ("user", "bundled"):
        return False
    if entry.get("status") == "failed":
        return age_hours(entry.get("updatedAt")) >= float(config["retryFailedHours"])
    if app and is_researched(app):
        # Older lookups came from memory alone; redo them once with sources, and
        # again whenever the program's keybinding config changes.
        if not entry.get("researched"):
            return True
        return entry.get("configFingerprint", "") != app_fingerprint(app)
    return False


def lookup(app: dict[str, Any], config: dict[str, Any], force: bool = False) -> str:
    key = str(app["key"])
    if key in NATIVE:
        entry = read_entry(key) or {}
        if entry.get("source") == "user" and not force:
            return "exists"
        return refresh_native(key) if force or native_stale(key) else "exists"
    with file_lock(f"lookup-{safe_name(key)}", blocking=False) as taken:
        if not taken:
            return "pending"
        entry = read_entry(key)
        if entry and not force and not needs_lookup(key, config, app):
            return "exists"
        if entry and entry.get("source") == "user" and not force:
            return "exists"
        # A lookup can't replace the plugin's own shortcuts, so don't run one.
        if is_bundled(key):
            return "exists"
        researched = is_researched(app)
        evidence = collect_evidence(app) if researched else None
        try:
            agent_name, _ = resolve_agent(config)
        except RuntimeError:
            agent_name = normalize_agent_name(config.get("agent") or "") or "agent"
        result: dict[str, Any]
        try:
            if researched:
                if has_local_evidence(evidence):
                    result = run_agent(app, config, evidence)
                else:
                    result = {"name": app.get("name") or app["key"], "sections": []}
                # Nothing in the local material: ask again from the web, sending only
                # the app's identity so no local text reaches a tool-enabled request.
                # A plugin's README is its only documentation; the web won't know more.
                if not result.get("sections") and app.get("kind") != "shell":
                    result = run_agent(app, config, None, web=True)
            else:
                result = run_agent(app, config, evidence)
        except subprocess.TimeoutExpired as error:
            msg = f"agent timed out after {error.timeout}s"
            log(f"{key}: {msg}")
            existing_sheet = read_json(shortcuts_path(key), {})
            if isinstance(existing_sheet, dict) and cast(
                "dict[str, Any]", existing_sheet
            ).get("sections"):
                return "failed"
            write_json(
                shortcuts_path(key),
                {
                    "key": key,
                    "status": "failed",
                    "error": msg,
                    "updatedAt": now_iso(),
                },
            )
            return "failed"
        except (RuntimeError, OSError, ValueError) as error:
            log(f"{key}: {error}")
            existing_sheet = read_json(shortcuts_path(key), {})
            if isinstance(existing_sheet, dict) and cast(
                "dict[str, Any]", existing_sheet
            ).get("sections"):
                return "failed"
            write_json(
                shortcuts_path(key),
                {
                    "key": key,
                    "status": "failed",
                    "error": str(error),
                    "updatedAt": now_iso(),
                },
            )
            return "failed"
        extra: dict[str, Any] = {}
        if researched:
            extra = {
                "researched": True,
                "configFingerprint": app_fingerprint(app),
                "configFiles": [
                    path
                    for path, _ in normalize_bindings((evidence or {}).get("bindings"))
                ],
            }
        write_json(
            shortcuts_path(key),
            {
                "key": key,
                **result,
                "source": agent_name,
                "model": model_for_agent(agent_name, config),
                **extra,
                "updatedAt": now_iso(),
            },
        )
        return "ready"


def start_background_lookup(key: str, force: bool = False) -> None:
    command = [
        sys.executable,
        str(Path(__file__).resolve()),
        "lookup",
        key,
        *(["--force"] if force else []),
    ]
    subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


# ---- output ----------------------------------------------------------------------


XKB_OPTION_BINDINGS: dict[str, tuple[str, str]] = {
    "omarchy:shift_caps_compose": ("SHIFT + Caps_Lock", "Compose key (XCompose)"),
    "compose:caps": ("Caps_Lock", "Compose key (XCompose)"),
    "caps:escape": ("Caps_Lock", "Escape (Caps Lock remap)"),
    "caps:swapescape": ("Caps_Lock", "Swap Caps Lock and Escape"),
    "caps:ctrl_modifier": ("Caps_Lock", "Ctrl (Caps Lock remap)"),
    "ctrl:nocaps": ("Caps_Lock", "Ctrl (Caps Lock remap)"),
    "ctrl:swapcaps": ("Caps_Lock", "Swap Caps Lock and Ctrl"),
    "grp:alts_toggle": ("Alt_L + Alt_R", "Switch keyboard layout"),
}


def xkb_option_bindings(kb_options: str) -> list[dict[str, str]]:
    """Map active XKB input:kb_options tokens to cheat-sheet shortcut rows."""
    rows: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for raw in (kb_options or "").split(","):
        token = raw.strip()
        spec = XKB_OPTION_BINDINGS.get(token)
        if spec and spec not in seen:
            seen.add(spec)
            rows.append({"keys": spec[0], "action": spec[1]})
    return rows


def hyprland_kb_options() -> str:
    """Read Hyprland's active input:kb_options string, or empty on failure."""
    try:
        out = subprocess.run(
            ["hyprctl", "getoption", "input:kb_options", "-j"],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    if out.returncode != 0 or not out.stdout.strip():
        return ""
    try:
        parsed: object = json.loads(out.stdout)
    except json.JSONDecodeError:
        return ""
    if not isinstance(parsed, dict):
        return ""
    raw_value = cast("dict[str, object]", parsed).get("str")
    return raw_value.strip() if isinstance(raw_value, str) else ""


def hyprland_bindings() -> list[dict[str, Any]]:
    direct = shutil.which("omarchy-menu-keybindings")
    cmd = (
        [direct, "--print"] if direct else ["omarchy", "menu", "keybindings", "--print"]
    )
    try:
        out = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    shortcuts: list[dict[str, str]] = []
    for line in out.stdout.splitlines():
        if "→" not in line:
            continue
        keys, action = line.split("→", 1)
        keys, action = re.sub(r"\s+", " ", keys).strip(), action.strip()
        if keys and action:
            shortcuts.append({"keys": keys, "action": action})
    shortcuts.extend(xkb_option_bindings(hyprland_kb_options()))
    return (
        [{"title": "Hyprland keybindings", "shortcuts": shortcuts}] if shortcuts else []
    )


def payload_for(app: dict[str, Any]) -> dict[str, Any]:
    key = str(app["key"])
    entry = read_entry(key) or {}
    pending = is_pending(key)
    if pending:
        status = "pending"
    elif entry.get("status") == "failed":
        status = "failed"
    elif entry:
        status = "ready"
    else:
        status = "missing"
    return {
        "app": {
            "key": key,
            "kind": app.get("kind", "gui"),
            "name": entry.get("name") or app.get("name") or key,
        },
        "status": status,
        "sections": entry.get("sections", []) if status == "ready" else [],
        "docsUrl": agent_lookup.valid_docs_url(entry.get("docsUrl")),
        "source": entry.get("source", ""),
        "updatedAt": entry.get("updatedAt", ""),
        "error": entry.get("error", "") if status == "failed" else "",
    }


def emit(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False))


# ---- commands --------------------------------------------------------------------


def resolve(
    app: dict[str, Any],
    window: dict[str, Any],
    apps: dict[str, dict[str, Any]],
    _config: dict[str, Any],
) -> dict[str, Any]:
    """Return one layer's stored shortcuts without spawning background lookups."""
    if app["key"] not in apps:
        app = remember(app, window)
    if app["key"] in NATIVE and native_stale(app["key"]):
        refresh_native(app["key"])
    return payload_for(app)


def cmd_current(args: argparse.Namespace) -> None:
    global \
        proven_herdr_pane_id, \
        herdr_pane_source, \
        herdr_multiple_clients, \
        herdr_pane_env
    proven_herdr_pane_id = herdr_pane_source = ""
    herdr_multiple_clients = False
    herdr_pane_env = None
    include_hyprland = not bool(getattr(args, "no_hyprland", False))
    window = active_window()
    if not window:
        empty_payload: dict[str, Any] = {
            "app": None,
            "status": "none",
            "sections": [],
            "layers": [],
            "supportsNoHyprland": True,
        }
        if include_hyprland:
            empty_payload["hyprland"] = hyprland_bindings()
        emit(empty_payload)
        return
    apps, config = load_apps(), load_config()
    layers = [resolve(app, window, apps, config) for app in app_chain(window, apps)]
    # The innermost app is still the top-level answer, so a reader that knows
    # nothing about layers gets the program the user is actually looking at.
    payload: dict[str, Any] = dict(layers[0])
    payload["layers"] = layers
    payload["supportsNoHyprland"] = True
    payload["window"] = {
        "class": window.get("class", ""),
        "title": window.get("title", ""),
    }
    if include_hyprland:
        payload["hyprland"] = hyprland_bindings()
    if proven_herdr_pane_id:
        payload["paneId"] = proven_herdr_pane_id
    if herdr_pane_source:
        payload["paneSource"] = herdr_pane_source
    if herdr_multiple_clients:
        payload["multipleHerdrClients"] = True
    emit(payload)


def app_for_key(key: str) -> dict[str, Any]:
    app = load_apps().get(key)
    if not app:
        emit({"error": f"unknown app key {key}"})
        sys.exit(1)
    return app


def cmd_show(args: argparse.Namespace) -> None:
    emit(payload_for(app_for_key(str(args.key))))


def cmd_lookup(args: argparse.Namespace) -> None:
    app = app_for_key(str(args.key))
    if args.background:
        start_background_lookup(app["key"], force=bool(args.force))
        emit({"key": app["key"], "result": "started"})
        return
    emit(
        {
            "key": app["key"],
            "result": lookup(app, load_config(), force=bool(args.force)),
        }
    )


def cmd_sync(args: argparse.Namespace) -> None:
    config = load_config()
    with file_lock("sync", blocking=False) as taken:
        if not taken:
            emit({"status": "busy"})
            return
        with file_lock("apps"):
            apps = load_apps(seed=False)
            scanned = scan_desktop(apps, config)
            new = sorted(k for k in scanned if k not in apps)
            removed = sorted(
                k
                for k, a in apps.items()
                if a.get("source") == "desktop" and k not in scanned
            )
            merged = {
                k: a
                for k, a in apps.items()
                if a.get("source") != "desktop" and k not in scanned
            }
            merged.update(scanned)
            save_apps(merged)
        todo = (
            []
            if args.no_lookup
            else [a for k, a in merged.items() if needs_lookup(k, config, a)]
        )
        results: dict[str, str] = {}
        if todo:
            from concurrent.futures import ThreadPoolExecutor

            def run_one(a: dict[str, Any]) -> str:
                return lookup(a, config)

            with ThreadPoolExecutor(
                max_workers=max(1, int(config["concurrency"]))
            ) as pool:
                for app, result in zip(todo, pool.map(run_one, todo), strict=True):
                    results[str(app["key"])] = result
        emit(
            {
                "status": "done",
                "apps": len(merged),
                "new": new,
                "removed": removed,
                "lookups": results,
            }
        )


def cmd_interactive_update(args: argparse.Namespace) -> None:
    key = str(args.key or "").strip()
    if not key:
        emit({"status": "failed", "error": "missing key"})
        return
    apps = load_apps()
    app = apps.get(key)
    if app is None:
        kind = key.split(":", 1)[0] if ":" in key else "gui"
        name = key.split(":", 1)[-1] if ":" in key else key
        app = {"key": key, "name": name, "kind": kind}
    launcher = shutil.which("omarchy-agent-prompt")
    if launcher:
        prompt = agent_lookup.interactive_update_prompt(
            app,
            shortcuts_path(key),
            PLUGIN_ROOT,
        )
        subprocess.Popen(
            [launcher, prompt],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
        emit({"status": "launched", "key": key, "launcher": "omarchy-agent-prompt"})
        return
    emit(
        {
            "status": "failed",
            "key": key,
            "launcher": "omarchy-agent-prompt",
            "error": "omarchy-agent-prompt not found in PATH",
        }
    )


def cmd_interactive_customize(args: argparse.Namespace) -> None:
    key = str(getattr(args, "key", "") or "").strip()
    app: dict[str, Any] | None = None
    output_path: Path | None = None
    if key:
        apps = load_apps()
        app = apps.get(key)
        if app is None:
            kind = key.split(":", 1)[0] if ":" in key else "gui"
            name = key.split(":", 1)[-1] if ":" in key else key
            app = {"key": key, "name": name, "kind": kind}
        output_path = shortcuts_path(key)
    launcher = shutil.which("omarchy-agent-prompt")
    if launcher:
        prompt = agent_lookup.interactive_customize_prompt(
            PLUGIN_ROOT,
            app=app,
            output_path=output_path,
        )
        subprocess.Popen(
            [launcher, prompt],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
        emit(
            {
                "status": "launched",
                "key": key,
                "launcher": "omarchy-agent-prompt",
            }
        )
        return
    emit(
        {
            "status": "failed",
            "key": key,
            "launcher": "omarchy-agent-prompt",
            "error": "omarchy-agent-prompt not found in PATH",
        }
    )


def cmd_list(_args: argparse.Namespace) -> None:
    rows: list[dict[str, Any]] = []
    for key, app in load_apps().items():
        payload = payload_for(app)
        rows.append(
            {
                "key": key,
                "name": payload["app"]["name"],
                "kind": app.get("kind"),
                "source": app.get("source"),
                "status": payload["status"],
                "shortcuts": sum(len(s["shortcuts"]) for s in payload["sections"]),
            }
        )
    emit({"apps": rows})


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    cur = sub.add_parser("current")
    cur.add_argument("--no-hyprland", action="store_true")
    cur.set_defaults(func=cmd_current)
    show = sub.add_parser("show")
    show.add_argument("key")
    show.set_defaults(func=cmd_show)
    look = sub.add_parser("lookup")
    look.add_argument("key")
    look.add_argument("--force", action="store_true")
    look.add_argument("--background", action="store_true")
    look.set_defaults(func=cmd_lookup)
    interactive = sub.add_parser("interactive-update")
    interactive.add_argument("key")
    interactive.set_defaults(func=cmd_interactive_update)
    customize = sub.add_parser("interactive-customize")
    customize.add_argument("--key", default="")
    customize.set_defaults(func=cmd_interactive_customize)
    sync = sub.add_parser("sync")
    sync.add_argument("--no-lookup", action="store_true")
    sync.set_defaults(func=cmd_sync)
    sub.add_parser("list").set_defaults(func=cmd_list)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
