"""Herdr launcher and pinned patched-Herdr checkout helpers for cheatsheet-setup."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import argparse

from setup_bindings import (
    apply_block,
    atomic_write_text,
    find_block_span,
    read_bindings_for_edit,
    remove_block,
)

REPO_ROOT = Path(__file__).resolve().parent.parent

HERDR_BLOCK_START = "-- >>> ntw.cheatsheet.herdr"
HERDR_BLOCK_END = "-- <<< ntw.cheatsheet.herdr"
HERDR_MANAGED_MARKER = "# >>> ntw.cheatsheet.herdr"
HERDR_LAUNCHER_SOURCE = REPO_ROOT / "scripts" / "cheatsheet-herdr"


def _has_managed_marker(path: Path, marker: str = HERDR_MANAGED_MARKER) -> bool:
    try:
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()[:3]
    except OSError:
        return False
    return any(line.strip() == marker for line in lines)


def _is_managed_launcher(path: Path) -> bool:
    if not path.is_file():
        return False
    if not path.is_symlink():
        return _has_managed_marker(path)
    source = path.resolve()
    return source.parts[-2:] == ("scripts", "cheatsheet-herdr") and (
        _has_managed_marker(source)
        or _has_managed_marker(
            source, '"""Launch a local Herdr client and retain the pane it displays.'
        )
    )


def _copy_launcher(path: Path) -> int:
    try:
        if not HERDR_LAUNCHER_SOURCE.is_file() or not os.access(
            HERDR_LAUNCHER_SOURCE, os.X_OK
        ):
            print(f"Missing executable: {HERDR_LAUNCHER_SOURCE}", file=sys.stderr)
            return 1
        if (
            path.is_file()
            and not path.is_symlink()
            and os.access(path, os.X_OK)
            and path.read_bytes() == HERDR_LAUNCHER_SOURCE.read_bytes()
        ):
            return 0
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as temp_dir:
            staged = Path(temp_dir) / path.name
            shutil.copy2(HERDR_LAUNCHER_SOURCE, staged)
            staged.replace(path)
    except OSError as exc:
        print(f"Could not install launcher at {path}: {exc}", file=sys.stderr)
        return 1
    print(f"Installed {path}")
    return 0


def _launcher_only(path: Path, *, apply: bool, restore: bool) -> int:
    exists = path.exists() or path.is_symlink()
    if exists and not _is_managed_launcher(path):
        print(f"Another file already uses {path}", file=sys.stderr)
        return 1
    if apply:
        return _copy_launcher(path)
    if restore:
        if exists:
            path.unlink()
            print(f"Removed {path}")
        return 0
    print("--launcher-only requires --apply or --restore", file=sys.stderr)
    return 2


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


def _restore_herdr(
    bindings_file: Path, launcher_link: Path, terminal_wrapper: Path, desktop_file: Path
) -> int:
    current = read_bindings_for_edit(bindings_file)
    if current is None:
        return 1
    updated, changed = remove_block(current, HERDR_BLOCK_START, HERDR_BLOCK_END)
    if changed:
        atomic_write_text(bindings_file, updated)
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
        if _is_managed_launcher(launcher_link):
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


def _check_herdr(
    bindings_file: Path, launcher_link: Path, terminal_wrapper: Path, desktop_file: Path
) -> int:
    has_launcher = (
        not launcher_link.is_symlink()
        and _is_managed_launcher(launcher_link)
        and os.access(launcher_link, os.X_OK)
    )
    has_wrapper = (
        terminal_wrapper.is_file()
        and _has_managed_marker(terminal_wrapper)
        and os.access(terminal_wrapper, os.X_OK)
    )
    has_desktop = desktop_file.is_file() and _has_managed_marker(desktop_file)
    bindings_block = render_herdr_bindings_block(terminal_wrapper)
    has_binding = False
    if bindings_file.is_file():
        lines = bindings_file.read_text(encoding="utf-8", errors="ignore").splitlines()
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


def _check_herdr_install_targets(
    launcher_link: Path, terminal_wrapper: Path, desktop_file: Path, *, force: bool
) -> bool:
    if (
        (launcher_link.exists() or launcher_link.is_symlink())
        and not _is_managed_launcher(launcher_link)
        and not force
    ):
        print(
            f"Refusing to overwrite unmanaged launcher: {launcher_link} (pass --force to overwrite).",
            file=sys.stderr,
        )
        return False
    for target in (terminal_wrapper, desktop_file):
        if (
            (target.exists() or target.is_symlink())
            and not _has_managed_marker(target)
            and not force
        ):
            print(
                f"Refusing to overwrite unmanaged file: {target} (pass --force to overwrite).",
                file=sys.stderr,
            )
            return False
    return True


def _apply_herdr(
    bindings_file: Path,
    launcher_link: Path,
    terminal_wrapper: Path,
    desktop_file: Path,
    *,
    force: bool,
) -> int:
    if not _check_herdr_install_targets(
        launcher_link, terminal_wrapper, desktop_file, force=force
    ):
        return 1
    current = read_bindings_for_edit(bindings_file)
    if current is None:
        return 1

    bindings_block = render_herdr_bindings_block(terminal_wrapper)
    if _copy_launcher(launcher_link):
        return 1
    atomic_write_text(terminal_wrapper, render_herdr_terminal_wrapper(launcher_link))
    terminal_wrapper.chmod(0o755)
    atomic_write_text(desktop_file, render_herdr_desktop_entry(terminal_wrapper))
    atomic_write_text(
        bindings_file,
        apply_block(current, bindings_block, HERDR_BLOCK_START, HERDR_BLOCK_END),
    )
    print(f"Wrote {terminal_wrapper} and {desktop_file}")
    print(f"Updated SUPER + CTRL + RETURN in {bindings_file}")
    print(
        "Reload Hyprland (`hyprctl reload`) and open a new Herdr window to use per-window tracking."
    )
    return 0


def _default_config_home() -> Path:
    config_env = os.environ.get("XDG_CONFIG_HOME", "").strip()
    return Path(config_env) if config_env else Path.home() / ".config"


def _default_data_home() -> Path:
    data_env = os.environ.get("XDG_DATA_HOME", "").strip()
    return Path(data_env) if data_env else Path.home() / ".local" / "share"


def cmd_herdr(args: argparse.Namespace) -> int:
    bindings_file = (
        (
            Path(args.bindings_file)
            if args.bindings_file
            else _default_config_home() / "hypr" / "bindings.lua"
        )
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
            else _default_data_home() / "applications"
        )
        .expanduser()
        .resolve()
    )
    launcher_link = bin_dir / "cheatsheet-herdr"
    terminal_wrapper = bin_dir / "cheatsheet-herdr-terminal"
    desktop_file = applications_dir / "Herdr.desktop"

    if args.launcher_only:
        return _launcher_only(launcher_link, apply=args.apply, restore=args.restore)
    if args.restore:
        return _restore_herdr(
            bindings_file, launcher_link, terminal_wrapper, desktop_file
        )
    if args.check:
        return _check_herdr(
            bindings_file, launcher_link, terminal_wrapper, desktop_file
        )
    if args.apply:
        return _apply_herdr(
            bindings_file,
            launcher_link,
            terminal_wrapper,
            desktop_file,
            force=args.force,
        )

    wrapper_text = render_herdr_terminal_wrapper(launcher_link)
    desktop_text = render_herdr_desktop_entry(terminal_wrapper)
    bindings_block = render_herdr_bindings_block(terminal_wrapper)

    print(f"# Copy {HERDR_LAUNCHER_SOURCE} to {launcher_link}")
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


def _fetch_pinned_commit(repo_dir: Path, commit: str) -> int:
    return subprocess.run(
        ["git", "-C", str(repo_dir), "fetch", "--no-tags", "origin", commit],
        check=False,
    ).returncode


def _checkout_pinned_commit(repo_dir: Path, commit: str) -> int:
    return subprocess.run(
        ["git", "-C", str(repo_dir), "checkout", "--detach", commit],
        check=False,
    ).returncode


def _run_patched_herdr_installer(install_sh: Path, mode: str, *, dry_run: bool) -> int:
    cmd = [str(install_sh), mode]
    if dry_run:
        cmd.append("--dry-run")
    return subprocess.run(cmd, check=False).returncode


def _verify_patched_herdr_removal(
    repo_dir: Path, commit: str, cache_marker: Path | None, *, dry_run: bool
) -> tuple[bool, str]:
    ok, err = _verify_pinned_checkout(repo_dir, commit)
    if ok or cache_marker is None or not cache_marker.is_file():
        return ok, err

    # A plugin upgrade may have changed the pin since the cache was installed.
    clean, clean_err = _check_clean_working_tree(repo_dir)
    if not clean:
        return False, clean_err
    if not dry_run and _fetch_pinned_commit(repo_dir, commit) == 0:
        _checkout_pinned_commit(repo_dir, commit)
        return _verify_pinned_checkout(repo_dir, commit)
    return False, err


def _remove_patched_herdr(
    repo_dir: Path, commit: str, cache_marker: Path | None, *, dry_run: bool
) -> int:
    install_sh = repo_dir / "install.sh"
    owned_cache = False
    if install_sh.is_file():
        ok, err = _verify_patched_herdr_removal(
            repo_dir, commit, cache_marker, dry_run=dry_run
        )
        if not ok:
            print(f"Error: {err}", file=sys.stderr)
            return 1
        result = _run_patched_herdr_installer(
            install_sh, "--uninstall", dry_run=dry_run
        )
        if result != 0:
            return result
        owned_cache = cache_marker is not None and cache_marker.is_file()
    elif dry_run:
        print(
            f"[dry-run] No local clone at {repo_dir}; would skip install.sh --uninstall"
        )
    else:
        print(f"No local ntw-omarchy-herdr-patches clone found at {repo_dir}.")

    if not repo_dir.exists():
        return 0
    if dry_run:
        if owned_cache:
            print(f"[dry-run] Would remove managed repo cache: {repo_dir}")
    elif owned_cache and cache_marker is not None:
        shutil.rmtree(repo_dir, ignore_errors=True)
        cache_marker.unlink(missing_ok=True)
        print(f"Removed managed repo cache: {repo_dir}")
    elif cache_marker is None:
        print(f"Preserved custom --repo-dir: {repo_dir}")
    else:
        print(f"Preserved unmanaged checkout: {repo_dir}")
    return 0


def _prepare_patched_herdr_checkout(
    repo_dir: Path, repo_url: str, commit: str, cache_marker: Path | None
) -> int:
    if (repo_dir / ".git").exists():
        clean, clean_err = _check_clean_working_tree(repo_dir)
        if not clean:
            print(f"Error: {clean_err}", file=sys.stderr)
            return 1
        print(f"Fetching pinned commit {commit} in {repo_dir} ...")
    else:
        repo_dir.parent.mkdir(parents=True, exist_ok=True)
        print(f"Cloning {repo_url} -> {repo_dir} ...")
        result = subprocess.run(
            ["git", "clone", "--no-checkout", repo_url, str(repo_dir)],
            check=False,
        ).returncode
        if result != 0:
            print(f"Error: failed to clone {repo_url}.", file=sys.stderr)
            return result
        if cache_marker is not None:
            cache_marker.write_text("managed-by-cheatsheet-setup\n", encoding="utf-8")

    result = _fetch_pinned_commit(repo_dir, commit)
    if result != 0:
        print(
            f"Error: failed to fetch pinned commit {commit} from {repo_url}.",
            file=sys.stderr,
        )
        return result
    result = _checkout_pinned_commit(repo_dir, commit)
    if result != 0:
        print(f"Error: failed to check out pinned commit {commit}.", file=sys.stderr)
    return result


def _install_patched_herdr(
    repo_dir: Path,
    repo_url: str,
    commit: str,
    cache_marker: Path | None,
    *,
    dry_run: bool,
) -> int:
    print(
        "CAUTION: Do NOT report issues from a patched Herdr build to upstream Herdr developers."
    )
    print(
        "Reproduce on stock /usr/bin/herdr first, or report on ntwest/ntw-omarchy-herdr-patches."
    )
    print()
    install_sh = repo_dir / "install.sh"

    if dry_run and not install_sh.is_file():
        print(f"[dry-run] Would clone {repo_url} @ {commit} -> {repo_dir}")
        print(f"[dry-run] Would verify HEAD == {commit} (clean tree)")
        print(f"[dry-run] Would run {install_sh} --build --dry-run")
        return 0

    if not dry_run:
        result = _prepare_patched_herdr_checkout(
            repo_dir, repo_url, commit, cache_marker
        )
        if result != 0:
            return result
    ok, err = _verify_pinned_checkout(repo_dir, commit)
    if not ok:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    if not install_sh.is_file():
        print(f"Error: {install_sh} not found.", file=sys.stderr)
        return 1

    return _run_patched_herdr_installer(install_sh, "--build", dry_run=dry_run)


def cmd_patched_herdr(args: argparse.Namespace) -> int:
    """Clone and verify the pinned patched Herdr checkout before running its installer."""
    repo_dir_arg = str(getattr(args, "repo_dir", "") or "")
    repo_dir = _patched_herdr_repo_dir(repo_dir_arg)
    cache_marker = (
        None if repo_dir_arg.strip() else repo_dir.parent / PATCHED_HERDR_CACHE_MARKER
    )
    dry_run = bool(getattr(args, "dry_run", False))
    if getattr(args, "remove", False):
        return _remove_patched_herdr(
            repo_dir, PATCHED_HERDR_COMMIT, cache_marker, dry_run=dry_run
        )
    repo_url = str(getattr(args, "repo_url", "") or PATCHED_HERDR_REPO_URL)
    return _install_patched_herdr(
        repo_dir,
        repo_url,
        PATCHED_HERDR_COMMIT,
        cache_marker,
        dry_run=dry_run or not getattr(args, "install", False),
    )
