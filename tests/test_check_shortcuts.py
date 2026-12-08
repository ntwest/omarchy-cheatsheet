import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check-shortcuts.py"

SPEC = importlib.util.spec_from_file_location("check_shortcuts", SCRIPT)
assert SPEC
assert SPEC.loader
check_shortcuts = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check_shortcuts)


def make_valid_doc(**overrides):
    doc = {
        "key": "tui:yazi",
        "name": "Yazi",
        "source": "user",
        "checked": "2026-12-05",
        "sections": [
            {
                "title": "Navigation",
                "shortcuts": [
                    {"keys": "Left / Backspace", "action": "Parent folder"},
                    {"keys": "Ctrl + -", "action": "Zoom out"},
                    {"keys": "/", "action": "Search"},
                    {"keys": "Left/Right/Up/Down", "action": "Move cursor"},
                ],
            }
        ],
    }
    doc.update(overrides)
    return doc


class CheckShortcutsTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp = Path(self.tmpdir.name)

    def tearDown(self):
        self.tmpdir.cleanup()

    def write_json(self, filename: str, data) -> Path:
        path = self.tmp / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return path

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_valid_user_and_bundled_files_pass(self):
        user_file = self.write_json("tui_yazi.json", make_valid_doc())
        bundled_file = self.write_json(
            "app_foot.json",
            {
                "key": "app:foot",
                "name": "Foot",
                "source": "bundled",
                "sections": [
                    {
                        "title": "Windows",
                        "shortcuts": [
                            {"keys": "Ctrl + Shift + N", "action": "New window"},
                            {"keys": "Super + /", "action": "Toggle help"},
                            {"keys": "- / +", "action": "Adjust font size"},
                        ],
                    }
                ],
            },
        )
        empty_sections = self.write_json(
            "web_example.com.json",
            {"key": "web:example.com", "name": "Example", "sections": []},
        )
        res = self.run_cli(str(user_file), str(bundled_file), str(empty_sections))
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertEqual(res.stdout, "")

    def test_directory_scan_and_cli_errors(self):
        self.write_json("tui_yazi.json", make_valid_doc())
        res = self.run_cli(str(self.tmp))
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        # No arguments -> exit 2
        res_no_args = self.run_cli()
        self.assertEqual(res_no_args.returncode, 2)

        # Missing path -> exit 2
        res_missing = self.run_cli(str(self.tmp / "does_not_exist.json"))
        self.assertEqual(res_missing.returncode, 2)

        # Empty directory -> exit 2
        empty_dir = self.tmp / "empty"
        empty_dir.mkdir()
        res_empty = self.run_cli(str(empty_dir))
        self.assertEqual(res_empty.returncode, 2)

        # Unreadable file -> exit 2 (skip if running as root)
        if os.geteuid() != 0:
            unreadable = self.write_json(
                "tui_secret.json", make_valid_doc(key="tui:secret")
            )
            unreadable.chmod(0)
            try:
                res_unreadable = self.run_cli(str(unreadable))
                self.assertEqual(res_unreadable.returncode, 2)
            finally:
                unreadable.chmod(stat.S_IRUSR | stat.S_IWUSR)

    def test_invalid_json_and_non_object_root(self):
        bad_json = self.tmp / "tui_bad.json"
        bad_json.write_text("{not valid json", encoding="utf-8")
        res = self.run_cli(str(bad_json))
        self.assertEqual(res.returncode, 1)
        self.assertIn("invalid JSON", res.stdout)

        list_root = self.write_json("tui_list.json", [])
        res = self.run_cli(str(list_root))
        self.assertEqual(res.returncode, 1)
        self.assertIn("JSON object", res.stdout)

    def test_required_top_level_fields(self):
        p = self.write_json(
            "custom.json", {"key": "", "name": "   ", "sections": "nope"}
        )
        findings = check_shortcuts.validate_file(p)
        self.assertEqual(len(findings), 3)
        self.assertTrue(any("'key'" in f for f in findings))
        self.assertTrue(any("'name'" in f for f in findings))
        self.assertTrue(any("'sections'" in f for f in findings))

    def test_source_and_checked_rules(self):
        # source: user without checked
        doc = make_valid_doc()
        del doc["checked"]
        p1 = self.write_json("tui_yazi.json", doc)
        findings1 = check_shortcuts.validate_file(p1)
        self.assertEqual(len(findings1), 1)
        self.assertIn("'checked'", findings1[0])

        # source: user with blank checked
        p2 = self.write_json("tui_yazi.json", make_valid_doc(checked="   "))
        findings2 = check_shortcuts.validate_file(p2)
        self.assertEqual(len(findings2), 1)
        self.assertIn("'checked'", findings2[0])

        # invented source value
        p3 = self.write_json("tui_yazi.json", make_valid_doc(source="not-verified"))
        findings3 = check_shortcuts.validate_file(p3)
        self.assertEqual(len(findings3), 1)
        self.assertIn("'source'", findings3[0])

        # null source
        p4 = self.write_json("tui_yazi.json", make_valid_doc(source=None))
        findings4 = check_shortcuts.validate_file(p4)
        self.assertEqual(len(findings4), 1)
        self.assertIn("'source'", findings4[0])

    def test_disallowed_guess_indicator_fields(self):
        doc = make_valid_doc(verified=False, entries=[], application="Yazi")
        p = self.write_json("tui_yazi.json", doc)
        findings = check_shortcuts.validate_file(p)
        self.assertEqual(len(findings), 3)
        for field in ("verified", "entries", "application"):
            self.assertTrue(any(f"'{field}'" in f for f in findings))

    def test_filename_matches_sanitized_key(self):
        # Mismatch on prefixed filename fails
        p_bad = self.write_json("app_wrong.json", make_valid_doc(key="app:right"))
        findings = check_shortcuts.validate_file(p_bad)
        self.assertEqual(len(findings), 1)
        self.assertIn("app_right.json", findings[0])

        # Sanitization of characters outside A-Za-z0-9._-
        p_ok = self.write_json(
            "shell_foo_bar.json", make_valid_doc(key="shell:foo/bar")
        )
        self.assertEqual(check_shortcuts.validate_file(p_ok), [])

        # Non-prefixed filename is not subject to filename-key check
        p_other = self.write_json("draft.json", make_valid_doc(key="tui:yazi"))
        self.assertEqual(check_shortcuts.validate_file(p_other), [])

    def test_section_and_shortcut_limits(self):
        # 8 sections with 60 total shortcuts passes
        sections_ok = [
            {
                "title": f"Sec {i}",
                "shortcuts": [
                    {"keys": f"Ctrl + {i} {j}", "action": f"Action {i}-{j}"}
                    for j in range(7 if i < 4 else 8)
                ],
            }
            for i in range(8)
        ]
        self.assertEqual(sum(len(s["shortcuts"]) for s in sections_ok), 60)
        p_ok = self.write_json("tui_yazi.json", make_valid_doc(sections=sections_ok))
        self.assertEqual(check_shortcuts.validate_file(p_ok), [])

        # 9 sections fails
        sections_9 = [
            {
                "title": f"Sec {i}",
                "shortcuts": [{"keys": f"F{i + 1}", "action": f"Act {i}"}],
            }
            for i in range(9)
        ]
        p_9 = self.write_json("tui_yazi.json", make_valid_doc(sections=sections_9))
        findings_9 = check_shortcuts.validate_file(p_9)
        self.assertTrue(any("section count 9" in f for f in findings_9))

        # 61 shortcuts fails
        sections_61 = [
            {
                "title": "Many",
                "shortcuts": [
                    {"keys": f"g {i}", "action": f"Act {i}"} for i in range(61)
                ],
            }
        ]
        p_61 = self.write_json("tui_yazi.json", make_valid_doc(sections=sections_61))
        findings_61 = check_shortcuts.validate_file(p_61)
        self.assertTrue(any("total shortcuts 61" in f for f in findings_61))

        # Empty section shortcuts or empty title fails
        p_empty = self.write_json(
            "tui_yazi.json",
            make_valid_doc(sections=[{"title": "", "shortcuts": []}]),
        )
        findings_empty = check_shortcuts.validate_file(p_empty)
        self.assertEqual(len(findings_empty), 2)

    def test_action_length_and_required_row_fields(self):
        exact_60 = "a" * 60
        too_long = "a" * 61
        p = self.write_json(
            "tui_yazi.json",
            make_valid_doc(
                sections=[
                    {
                        "title": "Lengths",
                        "shortcuts": [
                            {"keys": "a", "action": exact_60},
                            {"keys": "b", "action": too_long},
                            {"keys": "", "action": ""},
                        ],
                    }
                ]
            ),
        )
        findings = check_shortcuts.validate_file(p)
        self.assertEqual(len(findings), 3)
        self.assertTrue(any("length 61" in f for f in findings))
        self.assertTrue(any("'keys'" in f for f in findings))
        self.assertTrue(any("'action'" in f for f in findings))

    def test_cli_flags_rejected_but_minus_keys_allowed(self):
        for bad_key in ("-z", "--undo", "--help", "-h / --help", "-f, --force"):
            self.assertTrue(
                check_shortcuts.has_cli_flag_key(bad_key), f"should reject {bad_key!r}"
            )

        for good_key in (
            "-",
            "Ctrl + -",
            "Ctrl + Shift + -",
            "- / +",
            "Ctrl + - / Ctrl + +",
            "F1-F12",
        ):
            self.assertFalse(
                check_shortcuts.has_cli_flag_key(good_key), f"should allow {good_key!r}"
            )

        p = self.write_json(
            "tui_yazi.json",
            make_valid_doc(
                sections=[
                    {
                        "title": "Flags",
                        "shortcuts": [
                            {"keys": "-z", "action": "Bad short flag"},
                            {"keys": "--undo", "action": "Bad long flag"},
                        ],
                    }
                ]
            ),
        )
        findings = check_shortcuts.validate_file(p)
        self.assertEqual(len(findings), 2)
        self.assertTrue(all("CLI flag" in f for f in findings))

    def test_joined_slash_key_rejected(self):
        for bad_key in (
            "Super + / / Super + Alt + /",
            "Super + Alt + / / Super + /",
            "/ / ?",
            "? / /",
            "? / Ctrl + /",
            "Ctrl + / / ?",
            "a / / b",
        ):
            self.assertTrue(
                check_shortcuts.has_joined_slash_key(bad_key),
                f"should reject {bad_key!r}",
            )

        for good_key in (
            "/",
            "Super + /",
            "Ctrl + /",
            "Left / Backspace",
            "Left/Right/Up/Down",
            "Ctrl + = / Ctrl + +",
        ):
            self.assertFalse(
                check_shortcuts.has_joined_slash_key(good_key),
                f"should allow {good_key!r}",
            )

        p = self.write_json(
            "tui_yazi.json",
            make_valid_doc(
                sections=[
                    {
                        "title": "Slash",
                        "shortcuts": [
                            {"keys": "Super + / / Super + Alt + /", "action": "Search"},
                        ],
                    }
                ]
            ),
        )
        findings = check_shortcuts.validate_file(p)
        self.assertEqual(len(findings), 1)
        self.assertIn("literal '/'", findings[0])

    def test_duplicate_rows_rejected(self):
        p = self.write_json(
            "tui_yazi.json",
            make_valid_doc(
                sections=[
                    {
                        "title": "First",
                        "shortcuts": [{"keys": "q", "action": "Quit"}],
                    },
                    {
                        "title": "Second",
                        "shortcuts": [{"keys": " q ", "action": "Quit "}],
                    },
                ]
            ),
        )
        findings = check_shortcuts.validate_file(p)
        self.assertEqual(len(findings), 1)
        self.assertIn("duplicate shortcut row", findings[0])

    def test_key_notation_consistency_validator(self):
        self.assertTrue(check_shortcuts.check_key_notation("Super + Arrows"))
        self.assertTrue(check_shortcuts.check_key_notation("Ctrl + Arrow key"))
        self.assertTrue(check_shortcuts.check_key_notation("Cmd + K"))
        self.assertTrue(check_shortcuts.check_key_notation("⌃ + K"))
        self.assertTrue(check_shortcuts.check_key_notation("Control + K"))
        self.assertTrue(check_shortcuts.check_key_notation("Space (hold or tap)"))
        self.assertTrue(check_shortcuts.check_key_notation("Ctrl+K"))
        self.assertTrue(check_shortcuts.check_key_notation("Alt + 1..9"))
        self.assertTrue(check_shortcuts.check_key_notation("Ctrl + 1-8"))
        self.assertTrue(check_shortcuts.check_key_notation("Space (hold)"))
        # Canonical notation passes cleanly.
        self.assertEqual(check_shortcuts.check_key_notation("Hold Space"), [])
        self.assertEqual(check_shortcuts.check_key_notation("Hold ALT + Alt_R"), [])
        self.assertEqual(
            check_shortcuts.check_key_notation("Super + (Left/Right/Up/Down)"), []
        )
        self.assertEqual(
            check_shortcuts.check_key_notation("Left / Right / Up / Down"), []
        )
        self.assertEqual(check_shortcuts.check_key_notation("Alt + 1\u20139"), [])
        self.assertEqual(check_shortcuts.check_key_notation("Ctrl + Shift + T"), [])

    def test_agent_sanitizer_normalizes_and_validates_output(self):
        helper_dir = str(Path(__file__).resolve().parent.parent / "helper")
        if helper_dir not in sys.path:
            sys.path.insert(0, helper_dir)
        import agent_lookup

        self.assertEqual(
            agent_lookup.normalize_shortcut_keys("Ctrl+Alt+Arrows"),
            "Ctrl + Alt + (Left/Right/Up/Down)",
        )
        self.assertEqual(
            agent_lookup.normalize_shortcut_keys("Arrows"),
            "Left / Right / Up / Down",
        )
        self.assertEqual(
            agent_lookup.normalize_shortcut_keys("Control + Arrow key"),
            "Ctrl + (Left/Right/Up/Down)",
        )
        self.assertEqual(
            agent_lookup.normalize_shortcut_keys("Alt + 1..9 / Ctrl + 1-8"),
            "Alt + 1\u20139 / Ctrl + 1\u20138",
        )
        self.assertEqual(
            agent_lookup.normalize_shortcut_keys("Space (hold)"),
            "Hold Space",
        )
        self.assertEqual(
            agent_lookup.normalize_shortcut_keys("Hold + Alt_R"),
            "Hold Alt_R",
        )
        # docsUrl validation in check-shortcuts.py
        p_good = self.write_json(
            "tui_yazi.json",
            make_valid_doc(docsUrl="https://yazi-rs.github.io/docs/quick-start"),
        )
        self.assertEqual(check_shortcuts.validate_file(p_good), [])
        p_bad = self.write_json(
            "tui_yazi.json", make_valid_doc(docsUrl="http://example.com")
        )
        self.assertTrue(
            any("docsUrl" in f for f in check_shortcuts.validate_file(p_bad))
        )
        cleaned = agent_lookup.sanitize_agent_sections(
            [
                {
                    "title": "Nav",
                    "shortcuts": [
                        {"keys": "Ctrl+Arrows", "action": "Move"},
                        {"keys": "Ctrl + Arrows", "action": "Move"},
                        {"keys": "--help", "action": "CLI flag"},
                    ],
                }
            ]
        )
        self.assertEqual(
            cleaned,
            [
                {
                    "title": "Nav",
                    "shortcuts": [
                        {"keys": "Ctrl + (Left/Right/Up/Down)", "action": "Move"}
                    ],
                }
            ],
        )


if __name__ == "__main__":
    unittest.main()
