from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from subprocess import CompletedProcess, TimeoutExpired
from unittest import TestCase
from unittest.mock import patch

from test_shortcuts import shortcuts


class ShortcutCharacterizationTests(TestCase):
    def test_binding_file_keeps_order_and_redacts_text_fields(self) -> None:
        text = """[keybindings]
quit = "q"
split = ["alt+h", "alt+h", "alt+v"]
[[keybindings]]
mods = "SUPER"
key = "RETURN"
chars = "example text"
[[keybindings]]
command = "foot --title example"
key = "F2"
"""
        self.assertEqual(
            shortcuts.parse_binding_file(text),
            [
                ("q", "quit"),
                ("alt+h", "split"),
                ("alt+v", "split"),
                ("SUPER + RETURN", "Send configured text"),
                ("F2", "foot"),
            ],
        )
        self.assertEqual(
            shortcuts.parse_binding("bind = SUPER, RETURN, exec, foot"),
            ("SUPER + RETURN", "exec foot"),
        )

    def test_herdr_config_only_reads_named_config_in_its_directory(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            config = home / ".config"
            herdr = config / "herdr"
            herdr.mkdir(parents=True)
            for path in (
                herdr / "config.toml",
                herdr / "other.toml",
                config / "herdr.toml",
            ):
                path.touch()
            with (
                patch.object(shortcuts, "HOME", home),
                patch.dict(os.environ, {"XDG_CONFIG_HOME": str(config)}),
            ):
                self.assertEqual(
                    shortcuts.config_candidates("herdr"),
                    [herdr / "config.toml", config / "herdr.toml"],
                )

    def test_uninstalled_program_can_supply_config_bindings(self) -> None:
        bindings = [("demo.conf", [("Ctrl+K", "Search")])]
        with (
            patch.object(shortcuts.shutil, "which", return_value=None),
            patch.object(shortcuts, "config_bindings", return_value=bindings),
        ):
            self.assertEqual(
                shortcuts.local_evidence({"key": "tui:demo"}),
                {"command": "demo", "bindings": bindings},
            )

    def test_evidence_merges_duplicate_source_paths_in_order(self) -> None:
        local = {"bindings": [("demo.conf", [("a", "First")])], "command": "demo"}
        extra = {
            "bindings": [("demo.conf", [("a", "First"), ("b", "Second")])],
            "command": "other",
        }
        with (
            patch.object(shortcuts, "local_evidence", return_value=local),
            patch.object(shortcuts, "_extract_extra_evidence", return_value=extra),
        ):
            self.assertEqual(
                shortcuts.collect_evidence({"key": "tui:demo"}),
                {
                    "command": "demo",
                    "bindings": [("demo.conf", [("a", "First"), ("b", "Second")])],
                },
            )

    def test_herdr_session_flag_takes_precedence_over_environment(self) -> None:
        with (
            patch.object(
                shortcuts,
                "proc_argv",
                return_value=[
                    "herdr",
                    "session",
                    "attach",
                    "first",
                    "--session=second",
                ],
            ),
            patch.object(
                shortcuts,
                "_trusted_herdr_executables",
                return_value=[Path("/usr/bin/herdr")],
            ),
            patch.object(shortcuts, "proc_executable", return_value=""),
            patch.object(shortcuts, "proc_read", return_value="HERDR_SESSION=third\0"),
            patch.object(shortcuts, "proc_start_ticks", return_value="123"),
        ):
            client = shortcuts.herdr_client_identity(42)
        self.assertIsNotNone(client)
        assert client is not None
        self.assertEqual(
            (client["session"], client["start"], client["observer"]),
            ("second", "123", False),
        )

    def test_nvim_deduplicates_before_adding_mode_suffix(self) -> None:
        data = {
            "leader": " ",
            "groups": [{"lhs": "<leader>u", "name": "ui"}],
            "maps": [
                {"lhs": " uu", "desc": "Toggle UI", "mode": "n"},
                {"lhs": " uu", "desc": "Toggle UI", "mode": "x"},
                {"lhs": " ux", "desc": "Visual action", "mode": "x"},
                {"lhs": "a", "desc": "First action", "mode": "n"},
            ],
        }
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(shortcuts, "DATA", Path(folder)),
            patch.object(shortcuts.shutil, "which", return_value="/usr/bin/nvim"),
            patch.object(
                shortcuts.subprocess,
                "run",
                return_value=CompletedProcess(
                    [], 0, f"@@KEYMAPS@@{json.dumps(data)}@@END@@", ""
                ),
            ),
        ):
            sections = shortcuts.nvim_keymaps()["sections"]
        self.assertEqual(
            [
                (section["title"], [row["action"] for row in section["shortcuts"]])
                for section in sections
            ],
            [
                ("Normal mode", ["First action"]),
                ("UI (Space u)", ["Toggle UI", "Visual action (visual)"]),
            ],
        )

    def test_native_failures_preserve_a_sheet_and_refresh_its_fingerprint(self) -> None:
        key = "tui:nvim"
        sheet = {"sections": [{"title": "Kept"}], "fingerprint": "old"}
        for error in (RuntimeError("failed"), TimeoutExpired("nvim", 12)):
            with (
                self.subTest(error=error),
                patch.object(shortcuts, "file_lock"),
                patch.object(shortcuts, "read_json", return_value=sheet),
                patch.object(shortcuts, "write_json") as write,
                patch.dict(
                    shortcuts.NATIVE,
                    {
                        key: {
                            "source": "nvim",
                            "fingerprint": lambda: "new",
                            "extract": lambda error=error: self._raise(error),
                        }
                    },
                ),
            ):
                self.assertEqual(shortcuts.refresh_native(key), "failed")
                self.assertEqual(
                    write.call_args.args[1], {**sheet, "fingerprint": "new"}
                )

    @staticmethod
    def _raise(error: Exception) -> dict[str, object]:
        raise error
