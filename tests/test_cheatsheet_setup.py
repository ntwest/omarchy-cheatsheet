import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "cheatsheet-setup.py"

SPEC = importlib.util.spec_from_file_location("cheatsheet_setup", SCRIPT)
assert SPEC
assert SPEC.loader
cheatsheet_setup = importlib.util.module_from_spec(SPEC)
sys.modules["cheatsheet_setup"] = cheatsheet_setup
SPEC.loader.exec_module(cheatsheet_setup)
import setup_herdr  # noqa: E402


class CheatsheetSetupTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp = Path(self.tmpdir.name)
        self.bindings_file = self.tmp / "hypr" / "bindings.lua"
        self.default_bindings_dir = self.tmp / "default-bindings"
        self.default_bindings_dir.mkdir(parents=True, exist_ok=True)
        self.data_dir = self.tmp / "data"
        self.prefs_file = self.tmp / "state" / "cheatsheet-prefs.json"
        self.config_file = self.data_dir / "config.json"

    def tearDown(self):
        self.tmpdir.cleanup()

    def run_cli(
        self, *args: str, env_overrides: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        env["XDG_CONFIG_HOME"] = str(self.tmp / "xdg-config")
        env["XDG_DATA_HOME"] = str(self.tmp / "xdg-data")
        env["XDG_STATE_HOME"] = str(self.tmp / "xdg-state")
        if env_overrides:
            env.update(env_overrides)
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *args],
            capture_output=True,
            text=True,
            check=False,
            env=env,
        )

    def write_file(self, path: Path, content: str) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    # ---- bindings tests -----------------------------------------------------

    def test_bindings_dry_run_generates_default_bindings(self) -> None:
        proc = self.run_cli(
            "bindings",
            "--dry-run",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("-- >>> ntw.cheatsheet", proc.stdout)
        self.assertIn("-- <<< ntw.cheatsheet", proc.stdout)
        for token in (
            "toggle ntw.cheatsheet",
            "toggleSearch",
            "switchTab",
            "previousTab",
            "pageUp",
            "pageDown",
            "cycleEdge",
            "cycleMonitor",
            "widen",
            "narrow",
            "toggleAllChords",
            "toggleGrouping",
            "toggleKeyHighlights",
            "toggleHelp",
            "togglePagingHints",
            "toggleKeepTab",
            "customizeWithAgent",
        ):
            self.assertIn(token, proc.stdout)
        self.assertEqual(proc.stdout.count("o.bind("), 22)
        self.assertFalse(self.bindings_file.exists())

    def test_bindings_custom_prefix_and_shift_dedup(self):
        entries = cheatsheet_setup.generate_bindings("SUPER + SHIFT + ALT")
        chords = [chord for chord, _, _ in entries]
        self.assertIn("SUPER + SHIFT + ALT + K", chords)
        self.assertIn("SUPER + SHIFT + ALT + equal", chords)
        self.assertIn("SUPER + SHIFT + ALT + minus", chords)
        # SHIFT + TAB should not duplicate SHIFT when prefix already has SHIFT
        self.assertIn("SUPER + SHIFT + ALT + TAB", chords)
        for chord in chords:
            self.assertEqual(chord.count("SHIFT"), 1)

    def test_bindings_conflict_detection_user_and_default_and_unbind(self):
        self.write_file(
            self.default_bindings_dir / "utilities.lua",
            'o.bind("SUPER + CTRL + ALT + K", "Default K", "cmd-k")\n'
            'o.bind("SUPER + CTRL + ALT + G", "Default G", "cmd-g")\n',
        )
        # User unbinds G, adds custom binding on O, and comments out L
        self.write_file(
            self.bindings_file,
            'hl.unbind("SUPER + CTRL + ALT + G")\n'
            '-- o.bind("SUPER + CTRL + ALT + L", "Commented", "ignored")\n'
            'o.bind("CTRL + SUPER + ALT + o", "Custom O", "my-cmd")\n',
        )

        # --apply should refuse due to K (default) and O (user, different mod order/case)
        proc = self.run_cli(
            "bindings",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("SUPER + CTRL + ALT + K", proc.stderr)
        self.assertIn("SUPER + CTRL + ALT + O", proc.stderr)
        # G was unbound, L was commented out
        self.assertNotIn("SUPER + CTRL + ALT + G", proc.stderr)
        self.assertNotIn("SUPER + CTRL + ALT + L", proc.stderr)
        # File was not modified
        self.assertNotIn(
            "-- >>> ntw.cheatsheet", self.bindings_file.read_text(encoding="utf-8")
        )

        # --apply --force writes anyway
        forced = self.run_cli(
            "bindings",
            "--apply",
            "--force",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(forced.returncode, 0, forced.stderr)
        self.assertIn(
            "-- >>> ntw.cheatsheet", self.bindings_file.read_text(encoding="utf-8")
        )

        # --check reports conflict and exits 1
        checked = self.run_cli(
            "bindings",
            "--check",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(checked.returncode, 1)

    def test_bindings_apply_check_and_remove_idempotent(self):
        original = (
            "-- Personal header\n"
            'o.bind("SUPER + SHIFT + R", "SSH", "alacritty -e ssh box")\n'
        )
        self.write_file(self.bindings_file, original)

        # Check fails before apply
        pre_check = self.run_cli(
            "bindings",
            "--check",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(pre_check.returncode, 1)

        # First apply
        apply1 = self.run_cli(
            "bindings",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(apply1.returncode, 0, apply1.stderr)
        text1 = self.bindings_file.read_text(encoding="utf-8")
        self.assertEqual(text1.count("-- >>> ntw.cheatsheet"), 1)
        self.assertIn('o.bind("SUPER + SHIFT + R"', text1)

        # Second apply with a different prefix replaces in place cleanly
        apply2 = self.run_cli(
            "bindings",
            "--apply",
            "--prefix",
            "SUPER + ALT",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(apply2.returncode, 0, apply2.stderr)
        text2 = self.bindings_file.read_text(encoding="utf-8")
        self.assertEqual(text2.count("-- >>> ntw.cheatsheet"), 1)
        self.assertIn("cheatsheet-keyboard.lua", text2)
        kb_text = (self.bindings_file.parent / "cheatsheet-keyboard.lua").read_text(
            encoding="utf-8"
        )
        self.assertIn('o.bind("SUPER + ALT + K"', kb_text)
        self.assertNotIn('o.bind("SUPER + CTRL + ALT + K"', kb_text)

        # Check passes now
        ok_check = self.run_cli(
            "bindings",
            "--check",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(ok_check.returncode, 0, ok_check.stdout)

        # Remove restores only user content
        rem1 = self.run_cli(
            "bindings",
            "--remove",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(rem1.returncode, 0, rem1.stderr)
        self.assertEqual(self.bindings_file.read_text(encoding="utf-8"), original)

        # Second remove is idempotent
        rem2 = self.run_cli(
            "bindings",
            "--remove",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(rem2.returncode, 0, rem2.stderr)

        # Check fails after remove
        post_check = self.run_cli(
            "bindings",
            "--check",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(post_check.returncode, 1)

    def test_bindings_include_dock_adds_optional_dock_hotkeys(self):
        proc = self.run_cli(
            "bindings",
            "--dry-run",
            "--include-dock",
            "--prefix",
            "SUPER + ALT",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn(
            'o.bind("SUPER + ALT + V", "Dock: toggle visibility"', proc.stdout
        )
        self.assertIn('o.bind("SUPER + ALT + J", "Dock: cycle position"', proc.stdout)
        self.assertNotIn("Dock: toggle exclusive", proc.stdout)
        self.assertEqual(proc.stdout.count("o.bind("), 24)

        without_dock = self.run_cli(
            "bindings",
            "--dry-run",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(without_dock.returncode, 0, without_dock.stderr)
        self.assertNotIn("Dock: toggle visibility", without_dock.stdout)

    def test_bindings_apply_replaces_managed_agent_chords(self) -> None:
        keyboard_file = self.bindings_file.with_name("cheatsheet-keyboard.lua")
        loader = (
            "-- >>> ntw.cheatsheet\n"
            f'pcall(dofile, "{keyboard_file}")\n'
            "-- <<< ntw.cheatsheet\n"
        )
        old_update = (
            'o.bind("SUPER + CTRL + ALT + U", "Cheat sheet: update app keys", '
            "\"omarchy-shell shell call ntw.cheatsheet updateAppKeys '{}'\")"
        )
        old_customize = (
            'o.bind("SUPER + CTRL + ALT + SHIFT + U", "Cheat sheet: customize with agent", '
            "\"omarchy-shell shell call ntw.cheatsheet customizeWithAgent '{}'\")"
        )
        custom = old_update.replace("ALT + U", "ALT + F9")
        self.write_file(self.bindings_file, loader)
        self.write_file(
            keyboard_file,
            f"-- >>> ntw.cheatsheet\n{old_update}\n{old_customize}\n"
            f"-- <<< ntw.cheatsheet\n\n{custom}\n",
        )
        args = (
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )

        applied = self.run_cli("bindings", "--apply", *args)

        self.assertEqual(applied.returncode, 0, applied.stderr)
        overlay = keyboard_file.read_text(encoding="utf-8")
        merged = old_customize.replace("ALT + SHIFT + U", "ALT + U")
        self.assertEqual(overlay.count(merged), 1)
        self.assertNotIn(old_update, overlay)
        self.assertNotIn(old_customize, overlay)
        self.assertIn(f"\n{custom}\n", overlay)
        self.assertEqual(
            self.bindings_file.read_text(encoding="utf-8").count("dofile"), 1
        )
        check = self.run_cli("bindings", "--check", *args)
        self.assertEqual(check.returncode, 0, check.stdout)

        reapplied = self.run_cli("bindings", "--apply", *args)
        self.assertEqual(reapplied.returncode, 0, reapplied.stderr)
        self.assertEqual(keyboard_file.read_text(encoding="utf-8"), overlay)

    def test_rebinds_apply_check_and_remove(self):
        original = '-- user header\no.bind("SUPER + SHIFT + R", "Custom", "echo hi")\n'
        self.bindings_file.parent.mkdir(parents=True, exist_ok=True)
        self.bindings_file.write_text(original, encoding="utf-8")
        overlay = self.bindings_file.parent / "shared-keyboard.lua"

        dry = self.run_cli(
            "rebinds",
            "--dry-run",
            "--bindings-file",
            str(self.bindings_file),
            "--overlay-file",
            str(overlay),
        )
        self.assertEqual(dry.returncode, 0, dry.stderr)
        self.assertIn("SUPER + Page_Up", dry.stdout)
        self.assertFalse(overlay.exists())

        pre_check = self.run_cli(
            "rebinds",
            "--check",
            "--bindings-file",
            str(self.bindings_file),
            "--overlay-file",
            str(overlay),
        )
        self.assertEqual(pre_check.returncode, 1)

        applied = self.run_cli(
            "rebinds",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
            "--overlay-file",
            str(overlay),
        )
        self.assertEqual(applied.returncode, 0, applied.stderr)
        self.assertTrue(overlay.is_file())
        self.assertIn(
            "-- >>> ntw.cheatsheet.rebinds",
            self.bindings_file.read_text(encoding="utf-8"),
        )

        ok_check = self.run_cli(
            "rebinds",
            "--check",
            "--bindings-file",
            str(self.bindings_file),
            "--overlay-file",
            str(overlay),
        )
        self.assertEqual(ok_check.returncode, 0, ok_check.stdout)

        removed = self.run_cli(
            "rebinds",
            "--remove",
            "--bindings-file",
            str(self.bindings_file),
            "--overlay-file",
            str(overlay),
        )
        self.assertEqual(removed.returncode, 0, removed.stderr)
        self.assertFalse(overlay.exists())
        self.assertEqual(self.bindings_file.read_text(encoding="utf-8"), original)

    def test_iso_layout_avoids_shifted_us_punctuation(self):
        proc = self.run_cli(
            "bindings",
            "--dry-run",
            "--layout",
            "iso",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn(
            'o.bind("SUPER + CTRL + ALT + S", "Cheat sheet: search"', proc.stdout
        )
        self.assertIn(
            'o.bind("SUPER + CTRL + ALT + RIGHT", "Cheat sheet: widen"', proc.stdout
        )
        self.assertIn(
            'o.bind("SUPER + CTRL + ALT + LEFT", "Cheat sheet: narrow"', proc.stdout
        )
        self.assertIn(
            'o.bind("SUPER + CTRL + ALT + HOME", "Cheat sheet: reset size"', proc.stdout
        )

        reb = self.run_cli(
            "rebinds",
            "--dry-run",
            "--layout",
            "iso",
            "--bindings-file",
            str(self.bindings_file),
        )
        self.assertEqual(reb.returncode, 0, reb.stderr)
        self.assertIn('"SUPER + code:34"', reb.stdout)
        self.assertIn('"SUPER + code:35"', reb.stdout)

        # Unmanaged hand-written overlay is preserved: missing rebinds are appended in a managed block
        # and cleanly stripped on --remove while keeping custom lines intact.
        manual_overlay = self.bindings_file.parent / "manual-keyboard.lua"
        manual_overlay.parent.mkdir(parents=True, exist_ok=True)
        manual_content = (
            '-- hand-written overlay\nbind("SUPER + TAB", "Custom cycle", fn)\n'
        )
        manual_overlay.write_text(manual_content, encoding="utf-8")
        merged = self.run_cli(
            "rebinds",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
            "--overlay-file",
            str(manual_overlay),
        )
        self.assertEqual(merged.returncode, 0, merged.stderr)
        self.assertIn("Preserved existing", merged.stdout)
        self.assertIn("5 missing unbind(s) and 12 missing binding(s)", merged.stdout)
        merged_text = manual_overlay.read_text(encoding="utf-8")
        self.assertTrue(merged_text.startswith(manual_content.rstrip("\n")))
        self.assertIn("-- >>> ntw.cheatsheet.rebinds.overlay", merged_text)
        self.assertNotIn('_cs_bind("SUPER + TAB"', merged_text)
        self.assertIn('_cs_bind("SUPER + Page_Up"', merged_text)
        merged_check = self.run_cli(
            "rebinds",
            "--check",
            "--bindings-file",
            str(self.bindings_file),
            "--overlay-file",
            str(manual_overlay),
        )
        self.assertEqual(merged_check.returncode, 0, merged_check.stderr)
        rem_manual = self.run_cli(
            "rebinds",
            "--remove",
            "--bindings-file",
            str(self.bindings_file),
            "--overlay-file",
            str(manual_overlay),
        )
        self.assertEqual(rem_manual.returncode, 0, rem_manual.stderr)
        self.assertIn("Preserved unmanaged overlay", rem_manual.stdout)
        self.assertEqual(manual_overlay.read_text(encoding="utf-8"), manual_content)

        # Unmanaged overlay that already has all recommended chords is left untouched.
        complete_overlay = self.bindings_file.parent / "complete-keyboard.lua"
        complete_text = (
            "-- Custom user overlay\n"
            + "\n".join(
                self.run_cli(
                    "rebinds", "--bindings-file", str(self.bindings_file)
                ).stdout.splitlines()[2:48]
            )
            + '\no.window("^herdr-foot$", { tag = "+terminal" })\n'
        )
        complete_overlay.write_text(complete_text, encoding="utf-8")
        noop = self.run_cli(
            "rebinds",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
            "--overlay-file",
            str(complete_overlay),
        )
        self.assertEqual(noop.returncode, 0, noop.stderr)
        self.assertIn("already present", noop.stdout)
        self.assertEqual(complete_overlay.read_text(encoding="utf-8"), complete_text)

        # --overlay-file pointing to --bindings-file is rejected with exit 2.
        same_path = self.run_cli(
            "rebinds",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
            "--overlay-file",
            str(self.bindings_file),
        )
        self.assertEqual(same_path.returncode, 2)

        # --check rejects when the loader block points at a different overlay path.
        other_overlay = self.bindings_file.parent / "other-keyboard.lua"
        other_overlay.write_text("-- managed elsewhere\n", encoding="utf-8")
        applied_default = self.run_cli(
            "rebinds",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
        )
        self.assertEqual(applied_default.returncode, 0, applied_default.stderr)
        mismatch = self.run_cli(
            "rebinds",
            "--check",
            "--bindings-file",
            str(self.bindings_file),
            "--overlay-file",
            str(other_overlay),
        )
        self.assertEqual(mismatch.returncode, 1)

        # Truncated/unmanaged overlay fails --check even when the hook exists.
        default_overlay = self.bindings_file.parent / "cheatsheet-keyboard.lua"
        default_overlay.write_text("", encoding="utf-8")
        empty_check = self.run_cli(
            "rebinds",
            "--check",
            "--bindings-file",
            str(self.bindings_file),
        )
        self.assertEqual(empty_check.returncode, 1)

        # Non-UTF-8 bindings.lua is refused instead of silently stripping bytes.
        bad_bindings = self.bindings_file.parent / "non-utf8-bindings.lua"
        bad_bindings.write_bytes(b"-- \xff\xfe\n")
        bad_apply = self.run_cli(
            "rebinds",
            "--apply",
            "--bindings-file",
            str(bad_bindings),
            "--overlay-file",
            str(self.bindings_file.parent / "bad-overlay.lua"),
        )
        self.assertEqual(bad_apply.returncode, 1)
        self.assertIn("non-UTF-8", bad_apply.stderr)
        self.assertEqual(bad_bindings.read_bytes(), b"-- \xff\xfe\n")

        rem = self.run_cli(
            "rebinds",
            "--remove",
            "--bindings-file",
            str(self.bindings_file),
            "--overlay-file",
            str(manual_overlay),
        )
        self.assertEqual(rem.returncode, 0, rem.stderr)
        self.assertTrue(manual_overlay.is_file())
        self.assertIn("Preserved unmanaged overlay", rem.stdout)

        # Malformed --prefix with quotes/newlines is rejected cleanly.
        bad = self.run_cli(
            "bindings",
            "--dry-run",
            "--prefix",
            'SUPER + ")\nos.execute("bad")',
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(bad.returncode, 2)

    def test_herdr_apply_check_and_restore(self):
        original = '-- user header\no.bind("SUPER + SHIFT + R", "Custom", "echo hi")\n'
        self.bindings_file.parent.mkdir(parents=True, exist_ok=True)
        self.bindings_file.write_text(original, encoding="utf-8")
        bin_dir = self.bindings_file.parent / "local-bin"
        apps_dir = self.bindings_file.parent / "local-apps"

        # Dry run prints plan without touching disk.
        dry = self.run_cli(
            "herdr",
            "--dry-run",
            "--bindings-file",
            str(self.bindings_file),
            "--bin-dir",
            str(bin_dir),
            "--applications-dir",
            str(apps_dir),
        )
        self.assertEqual(dry.returncode, 0, dry.stderr)
        self.assertIn("omarchy-launch-or-focus org.omarchy.herdr", dry.stdout)
        self.assertIn('hl.unbind("SUPER + CTRL + RETURN")', dry.stdout)
        self.assertFalse(bin_dir.exists())

        # Pre-apply check fails.
        pre = self.run_cli(
            "herdr",
            "--check",
            "--bindings-file",
            str(self.bindings_file),
            "--bin-dir",
            str(bin_dir),
            "--applications-dir",
            str(apps_dir),
        )
        self.assertEqual(pre.returncode, 1)

        # Apply installs the launcher copy, wrapper, desktop entry, and bindings block.
        bin_dir.mkdir()
        launcher = bin_dir / "cheatsheet-herdr"
        launcher.symlink_to(ROOT / "scripts" / "cheatsheet-herdr")
        applied = self.run_cli(
            "herdr",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
            "--bin-dir",
            str(bin_dir),
            "--applications-dir",
            str(apps_dir),
        )
        self.assertEqual(applied.returncode, 0, applied.stderr)
        self.assertFalse(launcher.is_symlink())
        self.assertTrue(os.access(launcher, os.X_OK))
        self.assertEqual(
            launcher.read_bytes(), (ROOT / "scripts" / launcher.name).read_bytes()
        )
        self.assertTrue((bin_dir / "cheatsheet-herdr-terminal").is_file())
        self.assertTrue((apps_dir / "Herdr.desktop").is_file())
        self.assertIn(
            "-- >>> ntw.cheatsheet.herdr",
            self.bindings_file.read_text(encoding="utf-8"),
        )

        # Check passes when all four managed pieces are in place.
        ok = self.run_cli(
            "herdr",
            "--check",
            "--bindings-file",
            str(self.bindings_file),
            "--bin-dir",
            str(bin_dir),
            "--applications-dir",
            str(apps_dir),
        )
        self.assertEqual(ok.returncode, 0, ok.stdout)

        # Restore removes managed pieces and restores original bindings.lua.
        restored = self.run_cli(
            "herdr",
            "--restore",
            "--bindings-file",
            str(self.bindings_file),
            "--bin-dir",
            str(bin_dir),
            "--applications-dir",
            str(apps_dir),
        )
        self.assertEqual(restored.returncode, 0, restored.stderr)
        self.assertFalse((bin_dir / "cheatsheet-herdr").exists())
        self.assertFalse((bin_dir / "cheatsheet-herdr-terminal").exists())
        self.assertFalse((apps_dir / "Herdr.desktop").exists())
        self.assertEqual(self.bindings_file.read_text(encoding="utf-8"), original)

        # Unmanaged Herdr.desktop is refused on --apply without --force and preserved on --restore.
        apps_dir.mkdir(parents=True, exist_ok=True)
        manual_desktop = apps_dir / "Herdr.desktop"
        manual_desktop.write_text(
            "[Desktop Entry]\nName=Custom Herdr\n", encoding="utf-8"
        )
        refuse = self.run_cli(
            "herdr",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
            "--bin-dir",
            str(bin_dir),
            "--applications-dir",
            str(apps_dir),
        )
        self.assertEqual(refuse.returncode, 1)
        self.assertIn("unmanaged file", refuse.stderr)
        rem = self.run_cli(
            "herdr",
            "--restore",
            "--bindings-file",
            str(self.bindings_file),
            "--bin-dir",
            str(bin_dir),
            "--applications-dir",
            str(apps_dir),
        )
        self.assertEqual(rem.returncode, 0, rem.stderr)
        self.assertTrue(manual_desktop.is_file())
        self.assertIn("Preserved unmanaged file", rem.stdout)

    # ---- override tests -----------------------------------------------------

    def test_override_copies_library_and_marks_checked(self):
        # Scaffold from library using bare name "btop" -> resolves to tui_btop.json
        proc = self.run_cli("override", "btop", "--data-dir", str(self.data_dir))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        dest = self.data_dir / "shortcuts" / "tui_btop.json"
        self.assertTrue(dest.is_file())

        # Mark checked with default date
        mark_default = self.run_cli(
            "override", "tui:btop", "--mark-checked", "--data-dir", str(self.data_dir)
        )
        self.assertEqual(mark_default.returncode, 0, mark_default.stderr)
        doc = json.loads(dest.read_text(encoding="utf-8"))
        self.assertEqual(doc["source"], "user")
        self.assertEqual(doc["checked"], date.today().isoformat())

        # Mark checked with explicit note
        mark_note = self.run_cli(
            "override",
            "tui:btop",
            "--mark-checked",
            "verified custom btop bindings",
            "--data-dir",
            str(self.data_dir),
        )
        self.assertEqual(mark_note.returncode, 0, mark_note.stderr)
        doc2 = json.loads(dest.read_text(encoding="utf-8"))
        self.assertEqual(doc2["source"], "user")
        self.assertEqual(doc2["checked"], "verified custom btop bindings")

    def test_override_mark_checked_rejects_invalid_override(self):
        dest = self.data_dir / "shortcuts" / "tui_yazi.json"
        self.write_file(
            dest,
            json.dumps(
                {
                    "key": "tui:yazi",
                    "name": "Yazi",
                    "sections": [
                        {
                            "title": "Bad",
                            "shortcuts": [{"keys": "--help", "action": "CLI flag"}],
                        }
                    ],
                },
                indent=2,
            )
            + "\n",
        )
        proc = self.run_cli(
            "override",
            "tui:yazi",
            "--mark-checked",
            "2026-12-06",
            "--data-dir",
            str(self.data_dir),
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("CLI flag", proc.stderr)
        # File must NOT have been marked as source=user
        unchanged = json.loads(dest.read_text(encoding="utf-8"))
        self.assertNotIn("source", unchanged)
        self.assertNotIn("checked", unchanged)

    def test_override_extract_scaffolds_all_extracted_rows(self) -> None:
        fake_evidence = {
            "command": "demo-app",
            "bindings": [
                {"keys": f"g {i}", "action": f"Jump to entry {i}", "kind": "general"}
                for i in range(121)
            ],
        }
        with mock.patch.object(
            cheatsheet_setup, "run_extractor", return_value=fake_evidence
        ):
            rc = cheatsheet_setup.main(
                [
                    "override",
                    "app:demo-app",
                    "--extract",
                    "--data-dir",
                    str(self.data_dir),
                ]
            )
        self.assertEqual(rc, 0)
        dest = self.data_dir / "shortcuts" / "app_demo-app.json"
        self.assertTrue(dest.is_file())
        doc = json.loads(dest.read_text(encoding="utf-8"))
        self.assertEqual(doc["key"], "app:demo-app")
        self.assertEqual(doc["name"], "Demo App")
        self.assertEqual(len(doc["sections"]), 1)
        self.assertEqual(len(doc["sections"][0]["shortcuts"]), 121)
        self.assertEqual(
            doc["sections"][0]["shortcuts"][-1],
            {"keys": "g 120", "action": "Jump to entry 120"},
        )

    # ---- prefs tests --------------------------------------------------------

    def test_prefs_round_trip_and_reset(self):
        # Seed config.json with an extra key to ensure preservation
        self.write_file(
            self.config_file, json.dumps({"agent": "auto", "concurrency": 5}) + "\n"
        )

        # Update all fields
        upd = self.run_cli(
            "prefs",
            "--rail-width",
            "320",
            "--horizontal-height",
            "260",
            "--keep-tab",
            "false",
            "--agent",
            "grok",
            "--prefs-file",
            str(self.prefs_file),
            "--config-file",
            str(self.config_file),
        )
        self.assertEqual(upd.returncode, 0, upd.stderr)
        prefs = json.loads(self.prefs_file.read_text(encoding="utf-8"))
        self.assertEqual(prefs["railWidth"], 320)
        self.assertEqual(prefs["horizontalHeight"], 260)
        self.assertIs(prefs["keepSelectedTab"], False)
        self.assertIs(prefs["hideXf86Keys"], False)

        cfg = json.loads(self.config_file.read_text(encoding="utf-8"))
        self.assertEqual(cfg["agent"], "grok")
        self.assertEqual(cfg["concurrency"], 5)

        # Reset sizes to auto (0 -> null) and keep-tab back to true
        reset = self.run_cli(
            "prefs",
            "--rail-width",
            "0",
            "--horizontal-height",
            "0",
            "--keep-tab",
            "true",
            "--prefs-file",
            str(self.prefs_file),
            "--config-file",
            str(self.config_file),
        )
        self.assertEqual(reset.returncode, 0, reset.stderr)
        prefs2 = json.loads(self.prefs_file.read_text(encoding="utf-8"))
        self.assertIsNone(prefs2["railWidth"])
        self.assertIsNone(prefs2["horizontalHeight"])
        self.assertIs(prefs2["keepSelectedTab"], True)

        # --show outputs current values
        shown = self.run_cli(
            "prefs",
            "--show",
            "--prefs-file",
            str(self.prefs_file),
            "--config-file",
            str(self.config_file),
        )
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn("agent: grok", shown.stdout)
        self.assertIn("keepSelectedTab: True", shown.stdout)
        self.assertIn("hideXf86Keys: False", shown.stdout)

    def test_prefs_hide_xf86_round_trip_and_preserves_other_prefs(self):
        self.write_file(
            self.prefs_file,
            json.dumps(
                {
                    "railWidth": 340,
                    "horizontalHeight": 240,
                    "keepSelectedTab": False,
                }
            )
            + "\n",
        )

        enable = self.run_cli(
            "prefs",
            "--hide-xf86",
            "true",
            "--prefs-file",
            str(self.prefs_file),
            "--config-file",
            str(self.config_file),
        )
        self.assertEqual(enable.returncode, 0, enable.stderr)
        prefs = json.loads(self.prefs_file.read_text(encoding="utf-8"))
        self.assertIs(prefs["hideXf86Keys"], True)
        self.assertEqual(prefs["railWidth"], 340)
        self.assertEqual(prefs["horizontalHeight"], 240)
        self.assertIs(prefs["keepSelectedTab"], False)
        self.assertIn("hideXf86Keys: True", enable.stdout)

        disable = self.run_cli(
            "prefs",
            "--hide-xf86",
            "false",
            "--prefs-file",
            str(self.prefs_file),
            "--config-file",
            str(self.config_file),
        )
        self.assertEqual(disable.returncode, 0, disable.stderr)
        prefs2 = json.loads(self.prefs_file.read_text(encoding="utf-8"))
        self.assertIs(prefs2["hideXf86Keys"], False)
        self.assertEqual(prefs2["railWidth"], 340)
        self.assertEqual(prefs2["horizontalHeight"], 240)
        self.assertIs(prefs2["keepSelectedTab"], False)
        self.assertIn("hideXf86Keys: False", disable.stdout)

    def test_prefs_rejects_invalid_values(self):
        bad_width = self.run_cli(
            "prefs",
            "--rail-width",
            "-10",
            "--prefs-file",
            str(self.prefs_file),
            "--config-file",
            str(self.config_file),
        )
        self.assertEqual(bad_width.returncode, 2)

        bad_agent = self.run_cli(
            "prefs",
            "--agent",
            "nonexistent-agent",
            "--prefs-file",
            str(self.prefs_file),
            "--config-file",
            str(self.config_file),
        )
        self.assertEqual(bad_agent.returncode, 2)

        bad_hide_xf86 = self.run_cli(
            "prefs",
            "--hide-xf86",
            "maybe",
            "--prefs-file",
            str(self.prefs_file),
            "--config-file",
            str(self.config_file),
        )
        self.assertEqual(bad_hide_xf86.returncode, 2)

    # ---- doctor tests -------------------------------------------------------

    def test_doctor_healthy_setup_passes(self):
        # Apply managed bindings
        apply_proc = self.run_cli(
            "bindings",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(apply_proc.returncode, 0, apply_proc.stderr)

        # Valid prefs, config, shell registration, and copied plugin.
        self.write_file(
            self.prefs_file,
            json.dumps(
                {"railWidth": 300, "horizontalHeight": None, "keepSelectedTab": True}
            )
            + "\n",
        )
        self.write_file(self.config_file, json.dumps({"agent": "auto"}) + "\n")
        shell_config = self.tmp / "shell.json"
        self.write_file(
            shell_config, json.dumps({"plugins": ["ntw.cheatsheet"]}) + "\n"
        )
        plugin_link = self.tmp / "plugins" / "ntw.cheatsheet"
        for file in cheatsheet_setup.REQUIRED_PLUGIN_FILES:
            self.write_file(plugin_link / file, "")
        self.write_file(plugin_link / "library" / "shortcuts.json", "{}")

        # One valid user override and one cached agent lookup
        self.write_file(
            self.data_dir / "shortcuts" / "tui_yazi.json",
            json.dumps(
                {
                    "key": "tui:yazi",
                    "name": "Yazi",
                    "source": "user",
                    "checked": "2026-12-06",
                    "sections": [
                        {
                            "title": "Nav",
                            "shortcuts": [{"keys": "q", "action": "Quit"}],
                        }
                    ],
                }
            )
            + "\n",
        )
        self.write_file(
            self.data_dir / "shortcuts" / "app_cached.json",
            json.dumps(
                {
                    "key": "app:cached",
                    "name": "Cached",
                    "source": "claude",
                    "sections": [],
                }
            )
            + "\n",
        )

        doc_proc = self.run_cli(
            "doctor",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
            "--data-dir",
            str(self.data_dir),
            "--prefs-file",
            str(self.prefs_file),
            "--config-file",
            str(self.config_file),
            "--shell-config",
            str(shell_config),
            "--plugin-link",
            str(plugin_link),
        )
        self.assertEqual(doc_proc.returncode, 0, doc_proc.stdout + doc_proc.stderr)
        self.assertIn("[OK  ] Plugin files:", doc_proc.stdout)
        self.assertIn("[OK  ] Plugin install:", doc_proc.stdout)
        self.assertIn("[OK  ] Library:", doc_proc.stdout)
        self.assertIn("[OK  ] Hyprland bindings:", doc_proc.stdout)
        self.assertIn("[OK  ] User overrides:", doc_proc.stdout)
        self.assertIn("[OK  ] Legacy user overrides:", doc_proc.stdout)
        self.assertIn("0 FAIL", doc_proc.stdout)

        (plugin_link / "Panel.qml").unlink()
        self.assertEqual(
            cheatsheet_setup.check_plugin_files(ROOT, plugin_link, shell_config)[
                0
            ].status,
            "FAIL",
        )
        (plugin_link / "Panel.qml").symlink_to(ROOT / "Panel.qml")
        self.assertEqual(
            cheatsheet_setup.check_plugin_files(ROOT, plugin_link, shell_config)[
                1
            ].status,
            "FAIL",
        )
        legacy_link = plugin_link.with_name("legacy")
        legacy_link.symlink_to(ROOT)
        self.assertEqual(
            cheatsheet_setup.check_plugin_files(ROOT, legacy_link, shell_config)[
                1
            ].status,
            "WARN",
        )

    def test_doctor_warns_about_active_legacy_overrides_of_bundled_sheets(self) -> None:
        legacy_dir = self.tmp / "xdg-data" / "funcoder-app-shortcuts" / "shortcuts"
        user = json.dumps({"source": "user", "sections": []})
        cached = json.dumps({"source": "claude", "sections": []})
        self.write_file(legacy_dir / "tui_herdr.json", user)
        self.write_file(legacy_dir / "app_foot.json", user)
        self.write_file(legacy_dir / "app_kitty.json", cached)
        self.write_file(legacy_dir / "app_not_bundled.json", user)
        (legacy_dir / "app_ghostty.json").write_bytes(b"\xff")
        self.write_file(self.data_dir / "shortcuts" / "tui_herdr.json", cached)
        foot = json.loads(
            (ROOT / "library" / "app_foot.json").read_text(encoding="utf-8")
        )
        foot["source"] = "user"
        foot["checked"] = "2026-12-15"
        self.write_file(self.data_dir / "shortcuts" / "app_foot.json", json.dumps(foot))

        result = self.run_cli(
            "doctor",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
            "--data-dir",
            str(self.data_dir),
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(
            f"[WARN] Legacy user overrides: 1 bundled entry(s) shadowed by {legacy_dir}: tui_herdr.json\n",
            result.stdout,
        )

    def test_doctor_flags_invalid_override_and_prefs(self):
        self.write_file(self.prefs_file, "{not valid json")
        self.write_file(
            self.data_dir / "shortcuts" / "tui_yazi.json",
            json.dumps(
                {
                    "key": "tui:yazi",
                    "name": "Yazi",
                    "source": "user",
                    "sections": [],
                }
            )
            + "\n",
        )
        doc_proc = self.run_cli(
            "doctor",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
            "--data-dir",
            str(self.data_dir),
            "--prefs-file",
            str(self.prefs_file),
            "--config-file",
            str(self.config_file),
        )
        self.assertEqual(doc_proc.returncode, 1)
        self.assertIn("[FAIL] Prefs:", doc_proc.stdout)
        self.assertIn("[FAIL] User overrides:", doc_proc.stdout)

        # Non-boolean hideXf86Keys is also flagged
        self.write_file(
            self.prefs_file,
            json.dumps({"hideXf86Keys": "yes"}) + "\n",
        )
        res = cheatsheet_setup.check_prefs_file(self.prefs_file)
        self.assertEqual(res.status, "FAIL")
        self.assertIn("hideXf86Keys", res.detail)

    def test_menu_lists_interactive_actions(self):
        proc = self.run_cli("menu", "--list-actions")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for action_id in (
            "bindings",
            "bindings-dock",
            "doctor",
            "rebinds",
            "herdr-apply",
            "herdr-restore",
            "desktop-app",
            "prefs",
        ):
            self.assertIn(f"{action_id}\t", proc.stdout)

    def test_desktop_app_install_check_and_remove(self):
        desktop_file = self.tmp / "applications" / "Cheatsheet Configuration.desktop"
        apply_proc = self.run_cli(
            "desktop-app", "--apply", "--desktop-file", str(desktop_file)
        )
        self.assertEqual(apply_proc.returncode, 0, apply_proc.stderr)
        self.assertTrue(desktop_file.is_file())
        text = desktop_file.read_text(encoding="utf-8")
        self.assertIn("Name=Cheatsheet Configuration", text)
        self.assertIn(
            "Exec=omarchy-shell shell call ntw.cheatsheet configure '{}'", text
        )

        check_proc = self.run_cli(
            "desktop-app", "--check", "--desktop-file", str(desktop_file)
        )
        self.assertEqual(check_proc.returncode, 0)

        remove_proc = self.run_cli(
            "desktop-app", "--remove", "--desktop-file", str(desktop_file)
        )
        self.assertEqual(remove_proc.returncode, 0)
        self.assertFalse(desktop_file.exists())

    def test_bindings_apply_migrates_unmanaged_cheatsheet_bindings_without_conflict(
        self,
    ):
        self.write_file(
            self.bindings_file,
            'o.bind("SUPER + CTRL + ALT + K", "Cheat sheet", "omarchy-shell shell toggle ntw.cheatsheet \'{}\'")\n'
            'o.bind("SUPER + CTRL + ALT + M", "Turn monitor back on", "true")\n',
        )
        proc = self.run_cli(
            "bindings",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("Migrated 1 existing unmanaged ntw.cheatsheet", proc.stdout)
        text = self.bindings_file.read_text(encoding="utf-8")
        self.assertEqual(text.count("omarchy-shell shell toggle ntw.cheatsheet"), 0)
        self.assertIn("cheatsheet-keyboard.lua", text)
        self.assertIn("Turn monitor back on", text)
        kb_text = (self.bindings_file.parent / "cheatsheet-keyboard.lua").read_text(
            encoding="utf-8"
        )
        self.assertEqual(kb_text.count("omarchy-shell shell toggle ntw.cheatsheet"), 1)

    def test_patched_herdr_pins_and_verifies_commit_before_running_installer(self):
        self.assertRegex(cheatsheet_setup.PATCHED_HERDR_COMMIT, r"^[0-9a-f]{40}$")

        repo_dir = self.tmp / "patched-herdr-repo"
        dry = self.run_cli(
            "patched-herdr", "--install", "--dry-run", "--repo-dir", str(repo_dir)
        )
        self.assertEqual(dry.returncode, 0, dry.stdout + dry.stderr)
        self.assertIn("Would clone", dry.stdout)
        self.assertIn(cheatsheet_setup.PATCHED_HERDR_COMMIT, dry.stdout)
        self.assertIn("CAUTION", dry.stdout)
        self.assertFalse(repo_dir.exists())

        # Unverified fake checkout must be rejected without running install.sh
        repo_dir.mkdir(parents=True)
        (repo_dir / ".git").mkdir()
        marker = self.tmp / "stub-calls.log"
        stub = repo_dir / "install.sh"
        stub.write_text(
            f'#!/bin/sh\necho "$@" >> "{marker}"\nexit 0\n', encoding="utf-8"
        )
        stub.chmod(0o755)

        refused_install = self.run_cli(
            "patched-herdr", "--install", "--dry-run", "--repo-dir", str(repo_dir)
        )
        self.assertNotEqual(refused_install.returncode, 0)
        self.assertFalse(marker.exists())

        refused_remove = self.run_cli(
            "patched-herdr", "--remove", "--repo-dir", str(repo_dir)
        )
        self.assertNotEqual(refused_remove.returncode, 0)
        self.assertFalse(marker.exists())

        # Real git upstream repo: clone + pin + verify + install + dirty rejection + remove
        upstream = self.tmp / "upstream-herdr"
        upstream.mkdir()
        git_env = {
            **os.environ,
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }
        subprocess.run(
            ["git", "init", str(upstream)], check=True, capture_output=True, env=git_env
        )
        up_stub = upstream / "install.sh"
        up_stub.write_text(
            f'#!/bin/sh\necho "$@" >> "{marker}"\nexit 0\n', encoding="utf-8"
        )
        up_stub.chmod(0o755)
        subprocess.run(
            ["git", "-C", str(upstream), "add", "install.sh"],
            check=True,
            capture_output=True,
            env=git_env,
        )
        subprocess.run(
            ["git", "-C", str(upstream), "commit", "-m", "pinned"],
            check=True,
            capture_output=True,
            env=git_env,
        )
        pinned_sha = subprocess.run(
            ["git", "-C", str(upstream), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
            env=git_env,
        ).stdout.strip()

        clone_dir = self.tmp / "cloned-herdr"
        with unittest.mock.patch.object(
            setup_herdr, "PATCHED_HERDR_COMMIT", pinned_sha
        ):
            rc = cheatsheet_setup.main(
                [
                    "patched-herdr",
                    "--install",
                    "--repo-url",
                    str(upstream),
                    "--repo-dir",
                    str(clone_dir),
                ]
            )
            self.assertEqual(rc, 0)
            self.assertIn("--build", marker.read_text(encoding="utf-8"))

            # Dirty existing checkout must be refused BEFORE checkout, preserving local edits
            dirty_content = "#!/bin/sh\n# local edit\nexit 99\n"
            (clone_dir / "install.sh").write_text(dirty_content, encoding="utf-8")
            ok, err = setup_herdr._verify_pinned_checkout(clone_dir, pinned_sha)
            self.assertFalse(ok)
            self.assertIn("dirty", err)
            rc_dirty = cheatsheet_setup.main(
                [
                    "patched-herdr",
                    "--install",
                    "--repo-url",
                    str(upstream),
                    "--repo-dir",
                    str(clone_dir),
                ]
            )
            self.assertNotEqual(rc_dirty, 0)
            self.assertEqual(
                (clone_dir / "install.sh").read_text(encoding="utf-8"), dirty_content
            )

            # Restore clean working tree and test --remove (custom --repo-dir must be preserved!)
            subprocess.run(
                ["git", "-C", str(clone_dir), "checkout", "--", "install.sh"],
                check=True,
                capture_output=True,
                env=git_env,
            )
            rc_rem = cheatsheet_setup.main(
                ["patched-herdr", "--remove", "--repo-dir", str(clone_dir)]
            )
            self.assertEqual(rc_rem, 0)
            self.assertIn("--uninstall", marker.read_text(encoding="utf-8"))
            self.assertTrue(clone_dir.exists())

        # Wrong pinned commit must stop on fetch/checkout and never execute install.sh
        bad_dir = self.tmp / "bad-herdr"
        marker.unlink(missing_ok=True)
        with unittest.mock.patch.object(setup_herdr, "PATCHED_HERDR_COMMIT", "0" * 40):
            rc_bad = cheatsheet_setup.main(
                [
                    "patched-herdr",
                    "--install",
                    "--repo-url",
                    str(upstream),
                    "--repo-dir",
                    str(bad_dir),
                ]
            )
            self.assertNotEqual(rc_bad, 0)
            self.assertFalse(marker.exists())

    def test_bindings_then_rebinds_then_remove_leaves_no_dangling_dofile(self):
        original = '-- user header\no.bind("SUPER + SHIFT + R", "Custom", "echo hi")\n'
        self.write_file(self.bindings_file, original)
        kb_file = self.bindings_file.parent / "cheatsheet-keyboard.lua"

        p1 = self.run_cli(
            "bindings",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(p1.returncode, 0, p1.stdout + p1.stderr)

        p2 = self.run_cli(
            "rebinds",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
        )
        self.assertEqual(p2.returncode, 0, p2.stdout + p2.stderr)
        self.assertEqual(
            self.bindings_file.read_text(encoding="utf-8").count("pcall(dofile,"), 1
        )
        self.assertIn("-- >>> ntw.cheatsheet", kb_file.read_text(encoding="utf-8"))
        self.assertIn(
            "-- >>> ntw.cheatsheet.rebinds.overlay",
            kb_file.read_text(encoding="utf-8"),
        )

        # Removing bindings keeps cheatsheet-keyboard.lua (rebinds still present) and loader.
        p3 = self.run_cli(
            "bindings",
            "--remove",
            "--bindings-file",
            str(self.bindings_file),
        )
        self.assertEqual(p3.returncode, 0, p3.stdout + p3.stderr)
        self.assertTrue(kb_file.is_file())
        self.assertNotIn("-- >>> ntw.cheatsheet\n", kb_file.read_text(encoding="utf-8"))
        self.assertIn(
            "-- >>> ntw.cheatsheet.rebinds.overlay",
            kb_file.read_text(encoding="utf-8"),
        )
        self.assertEqual(
            self.bindings_file.read_text(encoding="utf-8").count("pcall(dofile,"), 1
        )

        # Removing rebinds unlinks empty cheatsheet-keyboard.lua and strips the leftover loader.
        p4 = self.run_cli(
            "rebinds",
            "--remove",
            "--bindings-file",
            str(self.bindings_file),
        )
        self.assertEqual(p4.returncode, 0, p4.stdout + p4.stderr)
        self.assertFalse(kb_file.exists())
        self.assertNotIn("dofile", self.bindings_file.read_text(encoding="utf-8"))
        self.assertEqual(self.bindings_file.read_text(encoding="utf-8"), original)

    def test_rebinds_then_bindings_dedups_loader_and_rebinds_remove_keeps_bindings(
        self,
    ):
        original = '-- user header\no.bind("SUPER + SHIFT + R", "Custom", "echo hi")\n'
        self.write_file(self.bindings_file, original)
        kb_file = self.bindings_file.parent / "cheatsheet-keyboard.lua"

        p1 = self.run_cli(
            "rebinds",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
        )
        self.assertEqual(p1.returncode, 0, p1.stdout + p1.stderr)
        self.assertIn(
            "-- >>> ntw.cheatsheet.rebinds.overlay",
            kb_file.read_text(encoding="utf-8"),
        )
        self.assertIn(
            "-- >>> ntw.cheatsheet.rebinds",
            self.bindings_file.read_text(encoding="utf-8"),
        )

        p2 = self.run_cli(
            "bindings",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(p2.returncode, 0, p2.stdout + p2.stderr)
        b_text = self.bindings_file.read_text(encoding="utf-8")
        self.assertEqual(b_text.count("pcall(dofile,"), 1)
        self.assertIn("-- >>> ntw.cheatsheet\n", b_text)
        self.assertNotIn("-- >>> ntw.cheatsheet.rebinds", b_text)

        # Both checks pass.
        chk_b = self.run_cli(
            "bindings",
            "--check",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(chk_b.returncode, 0, chk_b.stdout + chk_b.stderr)
        chk_r = self.run_cli(
            "rebinds",
            "--check",
            "--bindings-file",
            str(self.bindings_file),
        )
        self.assertEqual(chk_r.returncode, 0, chk_r.stdout + chk_r.stderr)

        # Removing rebinds cleanly strips rebinds while keeping bindings intact.
        p3 = self.run_cli(
            "rebinds",
            "--remove",
            "--bindings-file",
            str(self.bindings_file),
        )
        self.assertEqual(p3.returncode, 0, p3.stdout + p3.stderr)
        self.assertTrue(kb_file.is_file())
        kb_text = kb_file.read_text(encoding="utf-8")
        self.assertNotIn("-- >>> ntw.cheatsheet.rebinds.overlay", kb_text)
        self.assertNotIn("SUPER + Page_Up", kb_text)
        self.assertIn("-- >>> ntw.cheatsheet", kb_text)

        chk_b2 = self.run_cli(
            "bindings",
            "--check",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(chk_b2.returncode, 0, chk_b2.stdout + chk_b2.stderr)
        chk_r2 = self.run_cli(
            "rebinds",
            "--check",
            "--bindings-file",
            str(self.bindings_file),
        )
        self.assertEqual(chk_r2.returncode, 1)

    def test_rebinds_apply_force_preserves_cheatsheet_bindings(self):
        self.write_file(self.bindings_file, "-- user header\n")
        kb_file = self.bindings_file.parent / "cheatsheet-keyboard.lua"

        p1 = self.run_cli(
            "bindings",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(p1.returncode, 0, p1.stdout + p1.stderr)

        p2 = self.run_cli(
            "rebinds",
            "--apply",
            "--force",
            "--layout",
            "iso",
            "--bindings-file",
            str(self.bindings_file),
        )
        self.assertEqual(p2.returncode, 0, p2.stdout + p2.stderr)
        kb_text = kb_file.read_text(encoding="utf-8")
        self.assertIn("-- >>> ntw.cheatsheet\n", kb_text)
        self.assertIn("omarchy-shell shell toggle ntw.cheatsheet", kb_text)
        self.assertIn("-- >>> ntw.cheatsheet.rebinds.overlay", kb_text)
        self.assertIn('"SUPER + code:34"', kb_text)
        self.assertEqual(
            self.bindings_file.read_text(encoding="utf-8").count("pcall(dofile,"), 1
        )

        chk_b = self.run_cli(
            "bindings",
            "--check",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(chk_b.returncode, 0, chk_b.stdout + chk_b.stderr)

    def test_rendered_dock_bindings_are_valid_lua(self):
        proc = self.run_cli(
            "bindings",
            "--include-dock",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        kb_file = self.bindings_file.parent / "cheatsheet-keyboard.lua"
        kb_text = kb_file.read_text(encoding="utf-8")
        self.assertIn('\\"$s\\"', kb_text)
        lua_bin = shutil.which("luac") or shutil.which("luajit")
        if lua_bin:
            check_cmd = (
                [lua_bin, "-p", str(kb_file)]
                if Path(lua_bin).name == "luac"
                else [lua_bin, "-bl", str(kb_file)]
            )
            res = subprocess.run(check_cmd, capture_output=True, text=True, check=False)
            self.assertEqual(res.returncode, 0, res.stderr)

    def test_rebinds_take_over_super_k_and_revert(self):
        proc = self.run_cli(
            "rebinds",
            "--take-over-super-k",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        kb_file = self.bindings_file.parent / "cheatsheet-keyboard.lua"
        kb_text = kb_file.read_text(encoding="utf-8")
        self.assertIn('bind("SUPER + K", "Cheat sheet"', kb_text)
        self.assertIn(
            'bind("SUPER + CTRL + ALT + K", "Keybindings", { menu = "learn.keybindings" })',
            kb_text,
        )
        lua_bin = shutil.which("luac") or shutil.which("luajit")
        if lua_bin:
            check_cmd = (
                [lua_bin, "-p", str(kb_file)]
                if Path(lua_bin).name == "luac"
                else [lua_bin, "-bl", str(kb_file)]
            )
            res = subprocess.run(check_cmd, capture_output=True, text=True, check=False)
            self.assertEqual(res.returncode, 0, res.stderr)

        # Re-applying without --take-over-super-k cleanly removes the swap.
        proc2 = self.run_cli(
            "rebinds",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
        )
        self.assertEqual(proc2.returncode, 0, proc2.stdout + proc2.stderr)
        kb_text2 = kb_file.read_text(encoding="utf-8")
        self.assertNotIn('bind("SUPER + K", "Cheat sheet"', kb_text2)
        self.assertNotIn('menu = "learn.keybindings"', kb_text2)

    def test_bindings_and_rebinds_super_k_both_orders_and_check(self):
        kb_file = self.bindings_file.parent / "cheatsheet-keyboard.lua"
        lua_bin = shutil.which("luac") or shutil.which("luajit")

        def assert_valid_lua(path: Path):
            if lua_bin:
                cmd = (
                    [lua_bin, "-p", str(path)]
                    if Path(lua_bin).name == "luac"
                    else [lua_bin, "-bl", str(path)]
                )
                res = subprocess.run(cmd, capture_output=True, text=True, check=False)
                self.assertEqual(res.returncode, 0, res.stderr)

        # Order A: bindings --apply -> rebinds --take-over-super-k --apply
        r1 = self.run_cli(
            "bindings",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
        r2 = self.run_cli(
            "rebinds",
            "--take-over-super-k",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
        )
        self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
        text = kb_file.read_text(encoding="utf-8")
        self.assertIn('bind("SUPER + K", "Cheat sheet"', text)
        self.assertIn(
            'bind("SUPER + CTRL + ALT + K", "Keybindings", { menu = "learn.keybindings" })',
            text,
        )
        self.assertLess(
            text.index("-- >>> ntw.cheatsheet\n"),
            text.index("-- >>> ntw.cheatsheet.rebinds.overlay"),
        )
        assert_valid_lua(kb_file)

        chk_yes = self.run_cli(
            "rebinds",
            "--take-over-super-k",
            "--check",
            "--bindings-file",
            str(self.bindings_file),
        )
        self.assertEqual(chk_yes.returncode, 0, chk_yes.stdout + chk_yes.stderr)

        # Revert to keep stock Super+K even while bindings block is present.
        r3 = self.run_cli(
            "rebinds",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
        )
        self.assertEqual(r3.returncode, 0, r3.stdout + r3.stderr)
        chk_no = self.run_cli(
            "rebinds",
            "--take-over-super-k",
            "--check",
            "--bindings-file",
            str(self.bindings_file),
        )
        self.assertEqual(chk_no.returncode, 1, chk_no.stdout + chk_no.stderr)

        # Order B: fresh file with rebinds --take-over-super-k --apply -> bindings --apply
        kb_file.unlink()
        self.bindings_file.write_text("", encoding="utf-8")
        r4 = self.run_cli(
            "rebinds",
            "--take-over-super-k",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
        )
        self.assertEqual(r4.returncode, 0, r4.stdout + r4.stderr)
        r5 = self.run_cli(
            "bindings",
            "--apply",
            "--bindings-file",
            str(self.bindings_file),
            "--default-bindings-dir",
            str(self.default_bindings_dir),
        )
        self.assertEqual(r5.returncode, 0, r5.stdout + r5.stderr)
        text_b = kb_file.read_text(encoding="utf-8")
        self.assertLess(
            text_b.index("-- >>> ntw.cheatsheet\n"),
            text_b.index("-- >>> ntw.cheatsheet.rebinds.overlay"),
        )
        self.assertIn('menu = "learn.keybindings"', text_b)
        assert_valid_lua(kb_file)

    def test_doctor_ignores_nvim_and_failed_cache_entries(self):
        shortcuts_dir = self.data_dir / "shortcuts"
        shortcuts_dir.mkdir(parents=True, exist_ok=True)
        (shortcuts_dir / "tui_nvim.json").write_text(
            json.dumps(
                {
                    "key": "tui:nvim",
                    "name": "Neovim",
                    "source": "nvim",
                    "sections": [],
                }
            ),
            encoding="utf-8",
        )
        (shortcuts_dir / "app_unknown.json").write_text(
            json.dumps({"key": "app:unknown", "status": "failed"}),
            encoding="utf-8",
        )
        res = cheatsheet_setup.check_user_overrides(self.data_dir)
        self.assertEqual(res.status, "OK", res.detail)
        self.assertIn("2 cached agent lookup(s)", res.detail)

    def test_configure_menu_commands_do_not_exit_parent_shell(self):
        qml = (
            Path(__file__).resolve().parent.parent / "ui" / "ConfigureMenu.qml"
        ).read_text(encoding="utf-8")
        for line in qml.splitlines():
            if "cmd:" in line:
                self.assertNotRegex(
                    line,
                    r";\s*exit\b",
                    f"ConfigureMenu cmd must not call bare `exit` (bypasses omarchy-show-done): {line}",
                )

    def test_rebinds_take_over_super_k_applies_when_shared_keyboard_exists(self):
        bindings = self.bindings_file
        shared = bindings.parent / "shared-keyboard.lua"
        overlay = bindings.parent / "cheatsheet-keyboard.lua"
        bindings.parent.mkdir(parents=True, exist_ok=True)
        shared.write_text(
            cheatsheet_setup.render_recommended_rebinds("us", take_over_super_k=False),
            encoding="utf-8",
        )
        bindings.write_text(
            f'dofile("{shared}")\n',
            encoding="utf-8",
        )
        rc = cheatsheet_setup.main(
            [
                "rebinds",
                "--take-over-super-k",
                "--apply",
                "--bindings-file",
                str(bindings),
            ]
        )
        self.assertEqual(rc, 0)
        self.assertTrue(overlay.is_file())
        overlay_text = overlay.read_text(encoding="utf-8")
        self.assertIn('bind("SUPER + K", "Cheat sheet"', overlay_text)
        self.assertIn('menu = "learn.keybindings"', overlay_text)

    def test_configure_menu_lists_take_over_super_k_before_keep_stock(self):
        qml = (
            Path(__file__).resolve().parent.parent / "ui" / "ConfigureMenu.qml"
        ).read_text(encoding="utf-8")
        take_over_pos = qml.find('id: "rebinds-super-k"')
        keep_pos = qml.find('id: "rebinds"')
        self.assertGreater(take_over_pos, 0)
        self.assertGreater(keep_pos, take_over_pos)
        self.assertIn("Don't Take Over Super+K", qml)


if __name__ == "__main__":
    unittest.main()
