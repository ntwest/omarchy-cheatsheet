#!/usr/bin/env python3
"""User-friendly setup, customization, and health check CLI for omarchy-cheatsheet."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
LIBRARY_DIR = REPO_ROOT / "library"
CHECK_SHORTCUTS_SCRIPT = REPO_ROOT / "scripts" / "check-shortcuts.py"
EXTRACTOR_SCRIPT = REPO_ROOT / "helper" / "shortcut_extractor.py"
_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from setup_bindings import (  # noqa: E402
    DEFAULT_OMARCHY_BINDINGS_DIR,
    DEFAULT_PREFIX,
    atomic_write_text,
    check_bindings_state,
    cmd_bindings,
    cmd_rebinds,
    sanitize_key,
)
from setup_bindings import (  # noqa: E402
    generate_bindings as generate_bindings,
)
from setup_bindings import (  # noqa: E402
    render_keyboard_loader_block as render_keyboard_loader_block,
)
from setup_bindings import (  # noqa: E402
    render_rebinds_hook as render_rebinds_hook,
)
from setup_bindings import (  # noqa: E402
    render_recommended_rebinds as render_recommended_rebinds,
)
from setup_herdr import (  # noqa: E402
    PATCHED_HERDR_CACHE_MARKER as PATCHED_HERDR_CACHE_MARKER,
)
from setup_herdr import (  # noqa: E402
    PATCHED_HERDR_COMMIT as PATCHED_HERDR_COMMIT,
)
from setup_herdr import (  # noqa: E402
    PATCHED_HERDR_REPO_URL,
    cmd_herdr,
    cmd_patched_herdr,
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
    "scripts/setup_bindings.py",
    "scripts/setup_herdr.py",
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


MAX_EXTRACTED_SECTIONS = 8
MAX_ACTION_LENGTH = 60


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
    for item in items:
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


def _extract_override(
    key: str, dest: Path, validate_file: Callable[[Path], list[str]]
) -> int:
    try:
        evidence = run_extractor(key)
    except (OSError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"error: extraction failed: {exc}", file=sys.stderr)
        return 1
    doc = build_doc_from_evidence(key, evidence)
    rendered = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    # Validate candidate before replacing any existing user override.
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8",
        prefix=f".{dest.stem}-",
        suffix=".json",
        dir=dest.parent,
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
    return 0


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
            result = _extract_override(key, dest, validate_file)
            if result != 0:
                return result
    else:
        print(f"Using existing override: {dest}")

    return _validate_override(dest, args.mark_checked, validate_file)


def _validate_override(
    dest: Path, mark_checked: str | None, validate_file: Callable[[Path], list[str]]
) -> int:
    if mark_checked is not None:
        note = mark_checked.strip() or date.today().isoformat()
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
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {}, str(exc)
    if not isinstance(loaded, dict):
        return {}, "root value must be a JSON object"
    return dict(cast("dict[str, object]", loaded)), None


def _apply_pref_options(
    args: argparse.Namespace, prefs_file: Path, prefs: dict[str, object]
) -> bool:
    prefs_changed = False
    if args.rail_width is not None:
        if args.rail_width < 0:
            print("error: --rail-width must be >= 0", file=sys.stderr)
            return False
        prefs["railWidth"] = args.rail_width if args.rail_width > 0 else None
        prefs_changed = True
    if args.horizontal_height is not None:
        if args.horizontal_height < 0:
            print("error: --horizontal-height must be >= 0", file=sys.stderr)
            return False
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
    return True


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

    if not _apply_pref_options(args, prefs_file, prefs):
        return 2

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


def _installed_plugin_root(path: Path) -> Path | None:
    return path if path.is_dir() and not path.is_symlink() else None


def check_plugin_files(
    repo_root: Path, plugin_link: Path, shell_config: Path
) -> list[CheckResult]:
    results: list[CheckResult] = []
    installed = _installed_plugin_root(plugin_link)
    root = installed or repo_root
    missing = [f for f in REQUIRED_PLUGIN_FILES if not (root / f).is_file()]
    if missing:
        results.append(
            CheckResult("FAIL", "Plugin files", f"Missing: {', '.join(missing)}")
        )
    else:
        results.append(
            CheckResult(
                "OK",
                "Plugin files",
                f"All {len(REQUIRED_PLUGIN_FILES)} required files present in {root}",
            )
        )

    if plugin_link.is_symlink():
        results.append(
            CheckResult(
                "WARN",
                "Plugin install",
                f"{plugin_link} is a symlink (run ./install.sh)",
            )
        )
    elif installed:
        linked = next((p for p in plugin_link.rglob("*") if p.is_symlink()), None)
        results.append(
            CheckResult("FAIL", "Plugin install", f"Found symlink: {linked}")
            if linked
            else CheckResult(
                "OK", "Plugin install", f"Installed directly at {plugin_link}"
            )
        )
    else:
        results.append(
            CheckResult(
                "WARN",
                "Plugin install",
                f"No installed directory at {plugin_link} (run ./install.sh)",
            )
        )

    results.append(_check_shell_registration(shell_config))
    return results


def _check_shell_registration(shell_config: Path) -> CheckResult:
    if not shell_config.is_file():
        return CheckResult("WARN", "Shell config", f"Not found: {shell_config}")

    shell_obj, err = read_json_object(shell_config)
    if err is not None:
        return CheckResult("FAIL", "Shell config", f"{shell_config}: {err}")
    plugins = shell_obj.get("plugins")
    if isinstance(plugins, list):
        for entry in cast("list[object]", plugins):
            if entry == "ntw.cheatsheet" or (
                isinstance(entry, dict)
                and cast("dict[str, object]", entry).get("id") == "ntw.cheatsheet"
            ):
                return CheckResult(
                    "OK", "Shell config", f"ntw.cheatsheet registered in {shell_config}"
                )
    return CheckResult(
        "WARN", "Shell config", f"ntw.cheatsheet not registered in {shell_config}"
    )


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


def check_legacy_overrides(data_dir: Path, legacy_dir: Path) -> CheckResult:
    shadowing: list[str] = []
    for legacy_path in sorted(legacy_dir.glob("*.json")):
        bundled, _ = read_json_object(LIBRARY_DIR / legacy_path.name)
        if not isinstance(bundled.get("sections"), list):
            continue
        legacy, _ = read_json_object(legacy_path)
        current, _ = read_json_object(data_dir / "shortcuts" / legacy_path.name)
        if legacy.get("source") == "user" and current.get("source") != "user":
            shadowing.append(legacy_path.name)

    label = "Legacy user overrides"
    if not shadowing:
        return CheckResult("OK", label, f"No bundled entries shadowed by {legacy_dir}")
    return CheckResult(
        "WARN",
        label,
        f"{len(shadowing)} bundled entry(s) shadowed by {legacy_dir}: {', '.join(shadowing)}",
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
        check_library_dir(
            (_installed_plugin_root(plugin_link) or REPO_ROOT) / "library"
        ),
        _check_tool_on_path(
            "omarchy-default-agent",
            "Default agent",
            "omarchy-default-agent not found on PATH (bundled library still works)",
        ),
        _check_bindings_result(bindings_file, default_dir),
        _check_tool_on_path("herdr", "Herdr", "herdr not found on PATH (optional)"),
        *check_prefs_and_config(prefs_file, config_file),
        check_user_overrides(data_dir),
        check_legacy_overrides(
            data_dir, paths.data_home / "funcoder-app-shortcuts" / "shortcuts"
        ),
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
    apply_actions = {
        "bindings": (["bindings"], "Apply default Hyprland bindings?"),
        "bindings-dock": (
            ["bindings", "--include-dock"],
            "Apply default + Omarchy Dock bindings?",
        ),
        "rebinds": (["rebinds"], "Apply layered chord rebinds (keep stock Super+K)?"),
        "rebinds-super-k": (
            ["rebinds", "--take-over-super-k"],
            "Apply layered chord rebinds + take over Super+K (moves stock Keybindings to Super+Ctrl+Alt+K)?",
        ),
        "herdr-apply": (
            ["herdr"],
            "Enable multi-window Herdr tracking (cheatsheet-herdr)?",
        ),
    }
    action = apply_actions.get(action_id)
    if action is not None:
        command, prompt = action
        main([*command, "--dry-run"])
        if not _menu_confirm(prompt):
            return 0
        result = main([*command, "--apply"])
    elif action_id == "herdr-restore":
        if not _menu_confirm("Restore stock Omarchy Herdr launcher and binding?"):
            return 0
        result = main(["herdr", "--restore"])
    elif action_id == "doctor":
        main(["bindings", "--check"])
        return main(["doctor"])
    elif action_id == "desktop-app":
        return main(["desktop-app", "--apply"])
    elif action_id == "prefs":
        return main(["prefs", "--show"])
    else:
        return 0

    if result == 0:
        _reload_hyprland()
    return result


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


def _add_bindings_parsers(sub: Any) -> None:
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


def _add_herdr_parsers(sub: Any) -> None:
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
    p_herdr.add_argument(
        "--launcher-only",
        action="store_true",
        help="Copy or remove only cheatsheet-herdr",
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


def _add_config_parsers(sub: Any) -> None:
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


def _add_misc_parsers(sub: Any) -> None:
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
    p_doc.add_argument("--plugin-link", default="", help="Path to the installed plugin")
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cheatsheet-setup.py",
        description="Customize omarchy-cheatsheet Hyprland bindings, overrides, preferences, and verify install health.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    _add_bindings_parsers(sub)
    _add_herdr_parsers(sub)
    _add_config_parsers(sub)
    _add_misc_parsers(sub)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    func = cast("Callable[[argparse.Namespace], int]", args.func)
    return func(args)


if __name__ == "__main__":
    raise SystemExit(main())
