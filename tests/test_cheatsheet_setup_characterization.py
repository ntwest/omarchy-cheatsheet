from __future__ import annotations

import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_cheatsheet_setup import SCRIPT, cheatsheet_setup, setup_herdr


class SetupCharacterizationTests(unittest.TestCase):
    def setUp(self) -> None:
        scratch = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(scratch)
        self.env = {
            "HOME": scratch,
            "XDG_CONFIG_HOME": str(self.root / "config"),
            "XDG_DATA_HOME": str(self.root / "data"),
            "XDG_STATE_HOME": str(self.root / "state"),
        }

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *args],
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, **self.env},
        )

    def test_both_lua_loaders_escape_the_path(self) -> None:
        loader_path = self.root / 'keys\\tab"\r\n.lua'
        expected = f'pcall(dofile, "{self.root.resolve()}/' + r'keys\\tab\"\r\n.lua")'
        for render in (
            cheatsheet_setup.render_keyboard_loader_block,
            cheatsheet_setup.render_rebinds_hook,
        ):
            with self.subTest(render=render.__name__):
                self.assertIn(expected, render(loader_path).splitlines())

    def test_rebinds_removal_preserves_symlink_and_custom_overlay(self) -> None:
        target = self.root / "custom.lua"
        target.write_text("-- custom\n", encoding="utf-8")
        overlay = self.root / "overlay.lua"
        overlay.symlink_to(target)
        args = ("rebinds", "--overlay-file", str(overlay))
        applied = self.run_cli(*args, "--apply")
        self.assertEqual(applied.returncode, 0, applied.stderr)
        self.assertIn("missing binding(s)", applied.stdout)
        removed = self.run_cli(*args, "--remove")
        self.assertEqual(removed.returncode, 0, removed.stderr)
        self.assertTrue(overlay.is_symlink())
        self.assertEqual(target.read_text(encoding="utf-8"), "-- custom\n")

    def test_non_utf8_bindings_stop_apply_and_cleanup(self) -> None:
        bindings = self.root / "bindings.lua"
        bindings.write_bytes(b"\xff")
        for command, mode in (
            ("rebinds", "--apply"),
            ("rebinds", "--remove"),
            ("herdr", "--apply"),
            ("herdr", "--restore"),
        ):
            with self.subTest(command=command, mode=mode):
                result = self.run_cli(command, mode, "--bindings-file", str(bindings))
                self.assertEqual(result.returncode, 1)
                self.assertEqual(
                    result.stderr,
                    f"Refusing to modify non-UTF-8 bindings file: {bindings}\n",
                )
                self.assertEqual(bindings.read_bytes(), b"\xff")
        self.assertFalse((self.root / ".local").exists())
        self.assertFalse((self.root / "cheatsheet-keyboard.lua").exists())

    def test_menu_apply_runs_preview_and_reloads_only_after_success(self) -> None:
        self.enterContext(mock.patch.dict(os.environ, self.env))
        with (
            mock.patch.object(
                cheatsheet_setup, "main", side_effect=[1, 3, 1, 0]
            ) as main,
            mock.patch.object(cheatsheet_setup, "_menu_confirm", return_value=True),
            mock.patch.object(cheatsheet_setup, "_reload_hyprland") as reload,
        ):
            self.assertEqual(cheatsheet_setup._run_menu_action("bindings-dock"), 3)
            reload.assert_not_called()
            self.assertEqual(cheatsheet_setup._run_menu_action("bindings-dock"), 0)
            reload.assert_called_once_with()
            self.assertEqual(
                main.call_args_list,
                [
                    mock.call(["bindings", "--include-dock", "--dry-run"]),
                    mock.call(["bindings", "--include-dock", "--apply"]),
                ]
                * 2,
            )

    def test_invalid_agent_still_persists_valid_preferences(self) -> None:
        result = self.run_cli("prefs", "--rail-width", "42", "--agent", "bogus")
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown agent", result.stderr)
        shown = self.run_cli("prefs", "--show")
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn("  railWidth: 42\n", shown.stdout)
        self.assertIn("  agent: auto\n", shown.stdout)

    def test_shell_config_accepts_string_and_object_plugin_registrations(self) -> None:
        config = self.root / "shell.json"
        for value in ('"ntw.cheatsheet"', '{"id":"ntw.cheatsheet"}'):
            with self.subTest(value=value):
                config.write_text(f'{{"plugins":[false,{value}]}}', encoding="utf-8")
                result = cheatsheet_setup.check_plugin_files(
                    self.root, self.root / "plugin-link", config
                )[-1]
                self.assertEqual(result.status, "OK")
                self.assertEqual(
                    result.detail, f"ntw.cheatsheet registered in {config}"
                )

    def test_patched_herdr_keeps_owned_cache_when_uninstaller_fails(self) -> None:
        self.enterContext(mock.patch.dict(os.environ, self.env))
        repo = self.root / "data" / "ntw-omarchy-herdr-patches" / "repo"
        repo.mkdir(parents=True)
        installer = repo / "install.sh"
        installer.touch()
        marker = repo.parent / cheatsheet_setup.PATCHED_HERDR_CACHE_MARKER
        marker.touch()
        self.enterContext(mock.patch("sys.stdout", new_callable=io.StringIO))
        with (
            mock.patch.object(
                setup_herdr, "_verify_pinned_checkout", return_value=(True, "")
            ),
            mock.patch.object(
                setup_herdr.subprocess, "run", return_value=mock.Mock(returncode=7)
            ) as run,
        ):
            self.assertEqual(cheatsheet_setup.main(["patched-herdr", "--remove"]), 7)
            run.assert_called_once_with([str(installer), "--uninstall"], check=False)
        self.assertTrue(installer.is_file())
        self.assertTrue(marker.is_file())
