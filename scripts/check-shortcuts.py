#!/usr/bin/env python3
"""Deterministic validator for omarchy-cheatsheet shortcut JSON files."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import cast

VALID_SOURCES = {"user", "bundled"}
DISALLOWED_TOP_LEVEL_FIELDS = ("verified", "entries", "application")
KNOWN_FILENAME_PREFIXES = ("app_", "tui_", "web_", "shell_")
MAX_SECTIONS = 8
MAX_ACTION_LENGTH = 60

CLI_LONG_FLAG_RE = re.compile(r"^--[A-Za-z0-9][A-Za-z0-9_-]*$")
CLI_SHORT_FLAG_RE = re.compile(r"^-[A-Za-z][A-Za-z0-9_-]*$")
ARROW_SHORTHAND_RE = re.compile(r"\b(?:Arrow\s+keys?|Arrows?)\b", re.IGNORECASE)
MAC_MODIFIER_RE = re.compile(r"\b(?:Cmd|Command|Option|Opt)\b", re.IGNORECASE)
UNICODE_MODIFIER_RE = re.compile(r"[⌃⌥⇧❖⌘]")
NON_CANONICAL_MOD_RE = re.compile(r"\b(?:Control|Meta|Mod[14])\b", re.IGNORECASE)
PROSE_OR_RE = re.compile(r"\bor\b", re.IGNORECASE)
TIGHT_MOD_PLUS_RE = re.compile(r"\b(?:Ctrl|Alt|Shift|Super)\+(?=\S)", re.IGNORECASE)
NON_CANONICAL_RANGE_RE = re.compile(
    r"(?:\b[0-9](?:\.\.|-)[0-9]\b|\bF\d+(?:\.\.|-)F?\d+\b)", re.IGNORECASE
)
PAREN_HOLD_RE = re.compile(r"\([^()]*\bhold\b[^()]*\)", re.IGNORECASE)


def sanitize_key(key: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", key)


def has_cli_flag_key(keys: str) -> bool:
    for part in re.split(r"[\s/,]+", keys.strip()):
        if not part:
            continue
        if CLI_LONG_FLAG_RE.match(part) or CLI_SHORT_FLAG_RE.match(part):
            return True
    return False


def has_joined_slash_key(keys: str) -> bool:
    if " / " not in keys:
        return False
    stripped = keys.strip()
    if " / / " in stripped or stripped.startswith("/ ") or stripped.endswith(" /"):
        return True
    if re.search(r"(?:^|\s|\+)/\s+/", stripped):
        return True
    return bool(re.search(r"/\s+/(?:\s|$)", stripped))


def check_key_notation(keys: str) -> list[str]:
    issues: list[str] = []
    if ARROW_SHORTHAND_RE.search(keys):
        issues.append(
            f"arrow shorthand {keys!r} must use explicit Left/Right/Up/Down choices"
        )
    if MAC_MODIFIER_RE.search(keys):
        issues.append(f"macOS modifier name in keys ({keys!r}); use Ctrl/Alt/Super")
    if UNICODE_MODIFIER_RE.search(keys):
        issues.append(
            f"raw Unicode modifier glyph in keys ({keys!r}); use Ctrl/Alt/Shift/Super"
        )
    if NON_CANONICAL_MOD_RE.search(keys):
        issues.append(
            f"non-canonical modifier name in keys ({keys!r}); use Ctrl/Alt/Super"
        )
    if PROSE_OR_RE.search(keys):
        issues.append(
            f"prose 'or' in keys ({keys!r}); use ' / ' or '(A/B)' for alternatives"
        )
    if TIGHT_MOD_PLUS_RE.search(keys):
        issues.append(f"missing spaces around '+' in keys ({keys!r}); use 'Ctrl + Key'")
    if NON_CANONICAL_RANGE_RE.search(keys):
        issues.append(
            f"non-canonical range in keys ({keys!r}); use en-dash (e.g. '1\u20139', 'F1\u2013F12')"
        )
    if PAREN_HOLD_RE.search(keys):
        issues.append(
            f"parenthetical hold note in keys ({keys!r}); use 'Hold <chord>' prefix"
        )
    return issues


def _validate_header(path: Path, data: dict[str, object], findings: list[str]) -> None:
    label = str(path)
    findings.extend(
        f"{label}: disallowed top-level field '{field}'"
        for field in DISALLOWED_TOP_LEVEL_FIELDS
        if field in data
    )

    key = data.get("key")
    if not isinstance(key, str) or not key.strip():
        findings.append(f"{label}: 'key' must be a non-empty string")
    elif path.name.startswith(KNOWN_FILENAME_PREFIXES):
        expected_name = f"{sanitize_key(key)}.json"
        if path.name != expected_name:
            findings.append(
                f"{label}: filename '{path.name}' does not match sanitized key '{expected_name}'"
            )

    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        findings.append(f"{label}: 'name' must be a non-empty string")

    if "docsUrl" in data:
        docs_url = data["docsUrl"]
        if not isinstance(docs_url, str) or not re.fullmatch(
            r"https://[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::\d+)?(?:/[^\s\x00-\x1f\x7f'\"`$;|<>\\(){}]*)?",
            docs_url,
        ):
            findings.append(
                f"{label}: 'docsUrl' must be a valid https:// URL without whitespace or shell metacharacters, got {docs_url!r}"
            )

    _validate_source(data, label, findings)


def _validate_source(data: dict[str, object], label: str, findings: list[str]) -> None:
    if "source" in data:
        source = data["source"]
        if not isinstance(source, str) or source not in VALID_SOURCES:
            findings.append(
                f"{label}: 'source' must be one of {sorted(VALID_SOURCES)}, got {source!r}"
            )
        elif source == "user":
            checked = data.get("checked")
            if not isinstance(checked, str) or not checked.strip():
                findings.append(
                    f"{label}: 'source' is 'user' so 'checked' must be a non-empty string"
                )


def _validate_keys(keys: str, label: str, findings: list[str]) -> None:
    if has_cli_flag_key(keys):
        findings.append(f"{label}: CLI flag stored as keys ({keys!r})")
    if has_joined_slash_key(keys):
        findings.append(f"{label}: literal '/' key joined with ' / ' ({keys!r})")
    findings.extend(f"{label}: {issue}" for issue in check_key_notation(keys))


def _validate_row(
    raw_row: object,
    row_label: str,
    seen_rows: set[tuple[str, str]],
    findings: list[str],
) -> None:
    if not isinstance(raw_row, dict):
        findings.append(f"{row_label}: shortcut must be a JSON object")
        return
    row = cast("dict[str, object]", raw_row)

    keys = row.get("keys")
    action = row.get("action")

    keys_str = keys if isinstance(keys, str) and keys.strip() else None
    action_str = action if isinstance(action, str) and action.strip() else None

    if keys_str is None:
        findings.append(f"{row_label}: 'keys' must be a non-empty string")
    else:
        _validate_keys(keys_str, row_label, findings)

    if action_str is None:
        findings.append(f"{row_label}: 'action' must be a non-empty string")
    elif len(action_str) > MAX_ACTION_LENGTH:
        findings.append(
            f"{row_label}: 'action' length {len(action_str)} exceeds maximum of {MAX_ACTION_LENGTH}"
        )

    if keys_str is not None and action_str is not None:
        pair = (keys_str.strip(), action_str.strip())
        if pair in seen_rows:
            findings.append(
                f"{row_label}: duplicate shortcut row ({keys_str!r}, {action_str!r})"
            )
        else:
            seen_rows.add(pair)


def _validate_section(
    raw_section: object,
    sec_label: str,
    seen_rows: set[tuple[str, str]],
    findings: list[str],
) -> None:
    if not isinstance(raw_section, dict):
        findings.append(f"{sec_label}: section must be a JSON object")
        return
    section = cast("dict[str, object]", raw_section)

    title = section.get("title")
    if not isinstance(title, str) or not title.strip():
        findings.append(f"{sec_label}: 'title' must be a non-empty string")

    raw_shortcuts = section.get("shortcuts")
    if not isinstance(raw_shortcuts, list) or not raw_shortcuts:
        findings.append(f"{sec_label}: 'shortcuts' must be a non-empty list")
        return
    shortcuts = cast("list[object]", raw_shortcuts)

    for row_idx, raw_row in enumerate(shortcuts):
        _validate_row(raw_row, f"{sec_label}.shortcuts[{row_idx}]", seen_rows, findings)


def validate_file(path: Path) -> list[str]:
    findings: list[str] = []
    label = str(path)

    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise OSError(f"{label}: unreadable file: {exc}") from exc

    try:
        raw_data: object = json.loads(raw)
    except json.JSONDecodeError as exc:
        return [
            f"{label}: invalid JSON ({exc.msg} at line {exc.lineno}, col {exc.colno})"
        ]

    if not isinstance(raw_data, dict):
        return [f"{label}: root value must be a JSON object"]
    data = cast("dict[str, object]", raw_data)

    _validate_header(path, data, findings)

    raw_sections = data.get("sections")
    if not isinstance(raw_sections, list):
        findings.append(f"{label}: 'sections' must be a list")
        return findings
    sections = cast("list[object]", raw_sections)

    if sections and len(sections) > MAX_SECTIONS:
        findings.append(
            f"{label}: section count {len(sections)} exceeds maximum of {MAX_SECTIONS}"
        )

    seen_rows: set[tuple[str, str]] = set()

    for sec_idx, raw_section in enumerate(sections):
        sec_label = f"{label}: section[{sec_idx}]"
        _validate_section(raw_section, sec_label, seen_rows, findings)

    return findings


def collect_targets(args: list[str]) -> tuple[list[Path], list[str]]:
    files: list[Path] = []
    errors: list[str] = []

    for arg in args:
        path = Path(arg)
        if not path.exists():
            errors.append(f"error: path does not exist: {arg}")
            continue
        if path.is_dir():
            dir_files = sorted(p for p in path.rglob("*.json") if p.is_file())
            if not dir_files:
                errors.append(f"error: no JSON files found in directory: {arg}")
                continue
            files.extend(dir_files)
        elif path.is_file():
            files.append(path)
        else:
            errors.append(f"error: unsupported path: {arg}")

    return files, errors


def main(argv: list[str] | None = None) -> int:
    raw_args = sys.argv[1:] if argv is None else argv
    if "--" in raw_args:
        sep = raw_args.index("--")
        opts, targets = raw_args[:sep], raw_args[sep + 1 :]
    else:
        opts, targets = raw_args, raw_args
    if any(a in ("-h", "--help") for a in opts):
        print("Usage: check-shortcuts.py [--] <file_or_dir ...>", file=sys.stderr)
        return 0
    if not targets:
        print("Usage: check-shortcuts.py [--] <file_or_dir ...>", file=sys.stderr)
        return 2

    files, errors = collect_targets(targets)
    if errors:
        for err in errors:
            print(err, file=sys.stderr)
        return 2

    all_findings: list[str] = []
    for file_path in files:
        try:
            all_findings.extend(validate_file(file_path))
        except OSError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2

    if all_findings:
        for finding in all_findings:
            print(finding)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
