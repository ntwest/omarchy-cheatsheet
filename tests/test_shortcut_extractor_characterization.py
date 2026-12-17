from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from test_shortcut_extractor import se


class ExtractorCharacterizationTests(unittest.TestCase):
    def test_evidence_checks_compiled_binary_before_config_help_and_manual(
        self,
    ) -> None:
        with TemporaryDirectory() as tmp:
            binary = Path(tmp) / "demo"
            binary.write_bytes(b"\x7fELF\0QShortcut\0Ctrl+E\0")
            with (
                patch.object(se, "find_desktop_file", return_value=None),
                patch.object(se, "pacman_owner", return_value="demo-package"),
                patch.object(se, "pacman_info", return_value={}),
                patch.object(se, "pacman_files", return_value=[]),
                patch.object(se, "_discover_config_files", return_value=[]),
                patch.object(se.shutil, "which", return_value="/usr/bin/man"),
                patch.object(
                    se,
                    "run_quietly",
                    side_effect=["Keybindings\nCtrl+H  Help", "No manual entry"],
                ) as run,
            ):
                evidence = se.extract_app_evidence({"command": str(binary)})

            self.assertEqual(evidence["command"], "demo")
            self.assertEqual(
                evidence["sources_checked"],
                [
                    f"pacman:-Qo:{binary}",
                    "pacman:-Qi:demo-package",
                    f"elf-qt:{binary}",
                    f"help:{binary}",
                    "man:demo",
                ],
            )
            self.assertEqual(evidence["bindings"][0]["keys"], "Ctrl+E")
            self.assertIn("Ctrl+H", evidence["help"])
            self.assertEqual(evidence["manual"], "")
            self.assertEqual(
                run.call_args_list[0].kwargs, {"timeout": 3, "headless": True}
            )

    def test_structured_binding_order_and_yazi_precedence(self) -> None:
        result = se.extract_json_bindings(
            '[{"bindings":{"Ctrl+B":["editor::Build"]},'
            '"on":["g","h"],"run":"cd /some/path","key":"Ctrl+X",'
            '"action":"ignored"}]'
        )
        self.assertEqual(
            [(row["keys"], row["action"]) for row in result],
            [("Ctrl+B", "Editor Build"), ("g h", "Cd")],
        )

    def test_config_formats_share_a_single_pass(self) -> None:
        result = se.extract_ini_conf_bindings(
            "shortcuts:\n  - key: ctrl+a\n  map ctrl+b send_text hidden\n"
            "  action: Open\n  action: Ignore\n"
        )
        self.assertEqual(
            [(row["keys"], row["action"], row["kind"]) for row in result],
            [("Ctrl+B", "Send configured text", "conf"), ("Ctrl+A", "Open", "yaml")],
        )

    def test_chord_alternatives_and_sequences(self) -> None:
        for raw, expected in (
            ("<Primary>n <Primary>t <Primary>n", "Ctrl+N / Ctrl+T"),
            ("Ctrl++;Alt+F2;Ctrl++", "Ctrl++ / Alt+F2"),
            (
                "Control + Insert Control+Shift+c XF86Copy",
                "Ctrl+Insert / Ctrl+Shift+C / XF86Copy",
            ),
            ("Ctrl+Space then c", "Ctrl+Space then c"),
        ):
            with self.subTest(raw=raw):
                self.assertEqual(se.normalize_keys(raw), expected)

    def test_discovery_orders_direct_files_and_ignores_external_symlinks(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "config"
            app = config / "demo"
            app.mkdir(parents=True)
            direct = config / "demorc"
            direct.touch()
            nested = app / "settings.toml"
            nested.touch()
            external = root / "outside.toml"
            external.touch()
            (app / "external.toml").symlink_to(external)
            with patch.object(se, "XDG_CONFIG_HOME", config):
                self.assertEqual(
                    se._discover_config_files(["../demo", "DEMO", "demo"])[:2],
                    [direct, nested],
                )
                self.assertNotIn(
                    app / "external.toml", se._discover_config_files(["demo"])
                )

    def test_desktop_command_uses_try_exec_when_wrappers_run_out(self) -> None:
        self.assertEqual(
            se._command_from_exec("env -i foot -e %U", "/bin/demo"), "demo"
        )
        self.assertEqual(
            se._command_from_exec("SAMPLE=1 foot -- python3 /opt/demo.py %U"),
            "demo.py",
        )

    def test_cli_target_prefers_existing_files_and_respects_explicit_kind(self) -> None:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "web:demo.desktop"
            path.touch()
            with (
                patch.object(se, "extract_app_evidence", return_value={}) as extract,
                patch("builtins.print"),
            ):
                self.assertEqual(
                    se.main([str(path), "--desktop", "other", "--json"]), 0
                )
                self.assertEqual(
                    se.main(["https://example.org/docs", "--kind", "tui", "--json"]),
                    0,
                )

        self.assertEqual(extract.call_args_list[0].args[0], {"desktop": str(path)})
        self.assertEqual(
            extract.call_args_list[1].args[0],
            {
                "kind": "tui",
                "url": "https://example.org/docs",
                "command": "example.org",
            },
        )
