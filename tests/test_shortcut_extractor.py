import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

HELPER_DIR = Path(__file__).resolve().parent.parent / "helper"
if str(HELPER_DIR) not in sys.path:
    sys.path.insert(0, str(HELPER_DIR))

import shortcut_extractor as se  # noqa: E402


class TestFilteringAndNormalization(unittest.TestCase):
    def test_cli_flag_filtering(self):
        for flag in (
            "--foo",
            "--no-color",
            "-z",
            "-h",
            "-v, --verbose",
            "-f <file>",
            "--config=/etc/a",
            "-abc",
        ):
            self.assertTrue(se.is_cli_flag(flag), f"expected CLI flag: {flag}")
            self.assertEqual(se.normalize_keys(flag), "")

        # Real keybindings must NOT be treated as CLI flags
        for chord in ("Ctrl+-", "Ctrl+Shift+-", "Alt+Left", "F1", "Esc", "Ctrl+Q"):
            self.assertFalse(se.is_cli_flag(chord), f"unexpected CLI flag: {chord}")
            self.assertTrue(se.normalize_keys(chord))

    def test_secret_filtering(self):
        self.assertTrue(se.is_secret_key_or_value("api_key", "abc"))
        self.assertTrue(se.is_secret_key_or_value("password", "hunter2"))
        self.assertTrue(
            se.is_secret_key_or_value("token", "ghp_123456789012345678901234567890")
        )
        self.assertTrue(
            se.is_secret_key_or_value("normal_key", "sk-abcdefghijklmnopqrstuv")
        )
        self.assertFalse(se.is_secret_key_or_value("Ctrl+S", "Save file"))

    def test_normalize_keys(self):
        self.assertEqual(se.normalize_keys("<Primary><Shift>t"), "Ctrl+Shift+T")
        self.assertEqual(se.normalize_keys("<Primary>n <Primary>t"), "Ctrl+N / Ctrl+T")
        self.assertEqual(se.normalize_keys("StandardKey.Quit"), "Ctrl+Q")
        self.assertEqual(se.normalize_keys("Qt.Key_Escape"), "Esc")
        self.assertEqual(se.normalize_keys("CTRL|SHIFT+t"), "Ctrl+Shift+T")
        self.assertEqual(se.normalize_keys("C-x"), "Ctrl+X")
        self.assertEqual(se.normalize_keys("^C"), "Ctrl+C")
        self.assertEqual(se.normalize_keys("Ctrl+F; F3"), "Ctrl+F / F3")
        self.assertEqual(
            se.normalize_keys("Control+Insert Control+Shift+c XF86Copy"),
            "Ctrl+Insert / Ctrl+Shift+C / XF86Copy",
        )
        self.assertEqual(se.normalize_keys("g h"), "g h")

    def test_deduplicate_preserves_order_and_upgrades_empty_action(self):
        raw = [
            {"keys": "Ctrl+S", "action": "", "source": "a", "kind": "qml"},
            {"keys": "Ctrl+Q", "action": "Quit", "source": "a", "kind": "qml"},
            {"keys": "Ctrl+S", "action": "Save", "source": "b", "kind": "qml"},
            {"keys": "Ctrl+Q", "action": "Quit", "source": "c", "kind": "qml"},
            {
                "keys": "--verbose",
                "action": "Verbose output",
                "source": "c",
                "kind": "help",
            },
        ]
        deduped = se.deduplicate_bindings(raw)
        self.assertEqual(len(deduped), 2)
        self.assertEqual(deduped[0]["keys"], "Ctrl+S")
        self.assertEqual(deduped[0]["action"], "Save")
        self.assertEqual(deduped[1]["keys"], "Ctrl+Q")


class TestDesktopEntryParser(unittest.TestCase):
    def test_parse_desktop_entry_actions_and_webapp(self):
        desktop_text = """
[Desktop Entry]
Name=My Web App
Exec=uwsm app -- chromium --app=https://app.example.com/inbox %U
StartupWMClass=chrome-app.example.com__inbox-Default
Actions=new-window;compose;

[Desktop Action new-window]
Name=New Window
Exec=chromium --new-window

[Desktop Action compose]
Name=Compose
Exec=chromium --app=https://app.example.com/compose
"""
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "mywebapp.desktop"
            p.write_text(desktop_text, encoding="utf-8")
            info = se.parse_desktop_file(p)

        self.assertEqual(info["name"], "My Web App")
        self.assertEqual(info["command"], "chromium")
        self.assertEqual(info["wm_class"], "chrome-app.example.com__inbox-Default")
        self.assertEqual(info["url"], "https://app.example.com/inbox")
        self.assertEqual(info["actions_list"], ["new-window", "compose"])
        self.assertIn("compose", info["actions"])
        self.assertEqual(info["actions"]["compose"]["Name"], "Compose")


class TestQtQmlExtractor(unittest.TestCase):
    def test_qml_shortcut_action_and_keys_handlers(self):
        qml = """
import QtQuick 2.15
import QtQuick.Controls 2.15

ApplicationWindow {
    // Toggle sidebar visibility
    Shortcut {
        sequence: "Ctrl+B"
        onActivated: toggleSidebar()
    }

    Shortcut {
        sequences: [StandardKey.Quit, "Ctrl+W"]
        id: quitAppShortcut
    }

    Action {
        text: qsTr("&Open File")
        shortcut: StandardKey.Open
    }

    Item {
        Keys.onEscapePressed: closePanel()
        Keys.onPressed: (event) => {
            if (event.modifiers & Qt.ControlModifier && event.key === Qt.Key_K) {
                openCommandPalette();
            } else if (event.key === Qt.Key_F2) {
                renameItem();
            }
        }
    }
}
"""
        bindings = se.extract_qml_bindings(qml, source="Panel.qml")
        by_key = {b["keys"]: b["action"] for b in bindings}

        self.assertEqual(by_key.get("Ctrl+B"), "Toggle Sidebar")
        self.assertIn("Ctrl+Q", by_key)
        self.assertIn("Ctrl+W", by_key)
        self.assertEqual(by_key.get("Ctrl+O"), "Open File")
        self.assertEqual(by_key.get("Esc"), "Close Panel")
        self.assertEqual(by_key.get("Ctrl+K"), "Open Command Palette")
        self.assertEqual(by_key.get("F2"), "Rename Item")

    def test_elf_qt_extraction_and_noise_filtering(self):
        fake_elf = (
            b"\x7fELF\x02\x01\x01\x00"
            b"Qt6Core\x00QShortcut\x00"
            b"Open Preferences\x00Ctrl+,\x00"
            b"StandardKey.SaveAs\x00"
            b"_ZN10QShortcutC1Ev\x00"
            b"Ctrl+%1\x00"
            b"https://example.com/Ctrl+A\x00"
            b'Shortcut { sequence: "Ctrl+Shift+P"; onActivated: showPalette() }\x00'
        )
        bindings = se.extract_elf_qt_bindings(fake_elf, source="/usr/bin/fakeqt")
        keys = {b["keys"] for b in bindings}
        self.assertIn("Ctrl+Shift+P", keys)
        self.assertIn("Ctrl+,", keys)
        self.assertIn("Ctrl+Shift+S", keys)
        self.assertFalse(any("%" in b["keys"] or "_Z" in b["keys"] for b in bindings))
        self.assertTrue(all(b["kind"] == "qt-elf" for b in bindings))

        # Non-Qt binary returns nothing
        self.assertEqual(
            se.extract_elf_qt_bindings(b"\x7fELFplain binary Ctrl+Q\x00"), []
        )


class TestGtkExtractor(unittest.TestCase):
    def test_gtk_ui_xml_extraction(self):
        ui_xml = """<?xml version="1.0" encoding="UTF-8"?>
<interface>
  <object class="GtkShortcutsWindow" id="help_overlay">
    <child>
      <object class="GtkShortcutsShortcut">
        <property name="title">Reopen closed tab</property>
        <property name="accelerator">&lt;Primary&gt;&lt;Shift&gt;t</property>
      </object>
    </child>
    <child>
      <object class="GtkShortcutsShortcut">
        <property name="title">New tab</property>
        <property name="accelerator">&lt;Primary&gt;n &lt;Primary&gt;t</property>
      </object>
    </child>
    <child>
      <object class="GtkModelButton">
        <property name="text">_Preferences</property>
        <property name="accel">&lt;Primary&gt;comma</property>
      </object>
    </child>
    <child>
      <object class="GtkButton" id="save_btn">
        <property name="label">_Save</property>
        <accelerator key="GDK_KEY_s" modifiers="GDK_CONTROL_MASK" signal="clicked"/>
      </object>
    </child>
  </object>
  <menu id="app-menu">
    <item>
      <attribute name="label">_Quit</attribute>
      <attribute name="accel">&lt;Primary&gt;q</attribute>
    </item>
  </menu>
</interface>
"""
        bindings = se.extract_gtk_ui_bindings(ui_xml, source="shortcuts.ui")
        by_key = {b["keys"]: b["action"] for b in bindings}

        self.assertEqual(by_key.get("Ctrl+Shift+T"), "Reopen closed tab")
        self.assertEqual(by_key.get("Ctrl+N / Ctrl+T"), "New tab")
        self.assertEqual(by_key.get("Ctrl+,"), "Preferences")
        self.assertEqual(by_key.get("Ctrl+S"), "Save")
        self.assertEqual(by_key.get("Ctrl+Q"), "Quit")

    def test_gtk_accels_extraction(self):
        accels = """
; gtk_accel_map rc-file
(gtk_accel_path "<Actions>/MainWindow/FileSave" "<Primary>s")
; (gtk_accel_path "<Actions>/MainWindow/FileOpen" "<Primary>o")
; (gtk_accel_path "<Actions>/MainWindow/UnboundAction" "")
"""
        bindings = se.extract_gtk_accels_bindings(accels, source="accels")
        by_key = {b["keys"]: b["action"] for b in bindings}
        self.assertEqual(by_key.get("Ctrl+S"), "File Save")
        self.assertEqual(by_key.get("Ctrl+O"), "File Open")
        self.assertEqual(len(bindings), 2)

    def test_gresource_extraction_via_cli(self):
        ui_xml = """<interface>
  <object class="GtkShortcutsShortcut">
    <property name="title">Find in page</property>
    <property name="accelerator">&lt;Primary&gt;f</property>
  </object>
</interface>"""
        with tempfile.TemporaryDirectory() as tmp:
            gres = Path(tmp) / "app.gresource"
            gres.write_bytes(b"GVariant")

            def fake_run(argv, timeout=5, headless=False):
                if argv[:2] == ["gresource", "list"]:
                    return (
                        "/org/gnome/App/gtk/help-overlay.ui\n/org/gnome/App/style.css\n"
                    )
                if argv[:2] == ["gresource", "extract"]:
                    return ui_xml
                return ""

            with (
                mock.patch("shutil.which", return_value="/usr/bin/gresource"),
                mock.patch.object(se, "run_quietly", side_effect=fake_run),
            ):
                bindings = se.extract_gresource_bindings(gres)

        self.assertEqual(len(bindings), 1)
        self.assertEqual(bindings[0]["keys"], "Ctrl+F")
        self.assertEqual(bindings[0]["action"], "Find in page")
        self.assertEqual(bindings[0]["kind"], "gresource")


class TestKdeKxmlguiExtractor(unittest.TestCase):
    def test_kxmlgui_xml_extraction(self):
        rc_xml = """<?xml version="1.0" encoding="UTF-8"?>
<gui name="kate" version="1">
  <ActionProperties>
    <Action name="file_open" shortcut="Ctrl+O"/>
    <Action name="edit_find" shortcut="Ctrl+F; F3" text="&amp;Find"/>
    <Action name="disabled_action" shortcut="none"/>
  </ActionProperties>
</gui>
"""
        bindings = se.extract_kxmlgui_bindings(rc_xml, source="kateui.rc")
        by_key = {b["keys"]: b["action"] for b in bindings}
        self.assertEqual(by_key.get("Ctrl+O"), "File open")
        self.assertEqual(by_key.get("Ctrl+F / F3"), "Find")
        self.assertEqual(len(bindings), 2)

    def test_kde_rc_ini_shortcuts(self):
        rc_text = """
[General]
Font=Noto Sans,10

[Shortcuts]
file_save=Ctrl+S
view_zoom_in=Ctrl++
unused_action=none

[Global Shortcuts]
launch_terminal=Ctrl+Alt+T,Ctrl+Alt+T,Launch Terminal
"""
        bindings = se.extract_kde_rc_bindings(rc_text, source="dolphinrc")
        by_key = {b["keys"]: b["action"] for b in bindings}
        self.assertEqual(by_key.get("Ctrl+S"), "File save")
        self.assertEqual(by_key.get("Ctrl++"), "View zoom in")
        self.assertEqual(by_key.get("Ctrl+Alt+T"), "Launch Terminal")
        self.assertEqual(len(bindings), 3)


class TestConfigExtractors(unittest.TestCase):
    def test_toml_extraction_and_secret_skipping(self):
        toml_text = """
[auth]
api_key = "sk-supersecretvalue1234567890"
password = "my-secret-password"

[[keyboard.bindings]]
key = "T"
mods = "Control|Shift"
action = "CreateNewTab"

[[keymap]]
on = ["g", "h"]
run = "cd ~"
desc = "Go home"

[shortcuts]
"Ctrl+Q" = "quit_app"
"""
        bindings = se.extract_toml_bindings(toml_text, source="config.toml")
        by_key = {b["keys"]: b["action"] for b in bindings}
        self.assertEqual(by_key.get("Ctrl+Shift+T"), "Create New Tab")
        self.assertEqual(by_key.get("g h"), "Go home")
        self.assertEqual(by_key.get("Ctrl+Q"), "Quit app")
        self.assertFalse(
            any(
                "secret" in str(b).lower() or "password" in str(b).lower()
                for b in bindings
            )
        )

    def test_json_extraction_vscode_and_zed(self):
        json_text = """
// User keybindings
[
  { "key": "ctrl+shift+p", "command": "workbench.action.showCommands" },
  {
    "context": "Editor",
    "bindings": {
      "ctrl+k": "editor::DeleteLine",
      "api_token": "ghp_123456789012345678901234567890"
    }
  }
]
"""
        bindings = se.extract_json_bindings(json_text, source="keybindings.json")
        by_key = {b["keys"]: b["action"] for b in bindings}
        self.assertIn("Ctrl+Shift+P", by_key)
        self.assertEqual(by_key.get("Ctrl+K"), "Editor Delete Line")
        self.assertEqual(len(bindings), 2)

    def test_ini_conf_and_yaml_extraction(self):
        conf_text = """
# Ghostty + Kitty + Hyprland + Foot styles
keybind = ctrl+t=new_tab
map ctrl+shift+c copy_to_clipboard
bind = SUPER, Return, exec, foot

[key-bindings]
scrollback-up-page = Shift+Page_Up
clipboard-copy = Control+Insert Control+Shift+c XF86Copy
api_token = Super+Secret

shortcuts:
  - key: Alt+Left
    action: Previous tab
"""
        bindings = se.extract_ini_conf_bindings(conf_text, source="app.conf")
        by_key = {b["keys"]: b["action"] for b in bindings}
        self.assertEqual(by_key.get("Ctrl+T"), "New tab")
        self.assertEqual(by_key.get("Ctrl+Shift+C"), "Copy to clipboard")
        self.assertEqual(by_key.get("Super+Enter"), "Exec, foot")
        self.assertEqual(by_key.get("Shift+PageUp"), "Scrollback up page")
        self.assertEqual(
            by_key.get("Ctrl+Insert / Ctrl+Shift+C / XF86Copy"), "Clipboard copy"
        )
        self.assertEqual(by_key.get("Alt+Left"), "Previous tab")
        self.assertFalse(any("token" in str(b).lower() for b in bindings))

    def test_lua_keymap_extraction(self):
        lua_text = """
vim.keymap.set("n", "<C-p>", telescope.find_files, { desc = "Find files" })
local keys = {
    { key = "t", mods = "CTRL|SHIFT", action = act.SpawnTab },
}
awful.key({ "Mod4", "Shift" }, "q", awesome.quit, { description = "Quit awesome" })
"""
        bindings = se.extract_lua_keymap_bindings(lua_text, source="init.lua")
        by_key = {b["keys"]: b["action"] for b in bindings}
        self.assertEqual(by_key.get("Ctrl+P"), "Find files")
        self.assertEqual(by_key.get("Ctrl+Shift+T"), "Spawn Tab")
        self.assertEqual(by_key.get("Super+Shift+Q"), "Quit awesome")


class TestHelpAndManExtraction(unittest.TestCase):
    def test_help_filters_cli_flags_and_extracts_keybindings(self):
        cli_only_help = """
Usage: demo [OPTIONS]

OPTIONS:
  -h, --help      Show help
  -v, --version   Show version
  --config FILE   Config path
"""
        self.assertFalse(se.has_keybinding_hints(cli_only_help))
        self.assertEqual(
            se.extract_help_or_man_bindings(cli_only_help, source="demo --help"), []
        )

        interactive_man = """
NAME
       demo - interactive viewer

OPTIONS
       -f, --force
              Force overwrite
       -z     Compress output

KEYBINDINGS
       q        Quit the viewer
       Ctrl+F   Search forward
       Esc      Cancel selection

SEE ALSO
       less(1)
"""
        self.assertTrue(se.has_keybinding_hints(interactive_man))
        bindings = se.extract_help_or_man_bindings(interactive_man, source="man:demo")
        by_key = {b["keys"]: b["action"] for b in bindings}
        self.assertEqual(by_key.get("Q"), "Quit the viewer")
        self.assertEqual(by_key.get("Ctrl+F"), "Search forward")
        self.assertEqual(by_key.get("Esc"), "Cancel selection")
        self.assertNotIn("-f, --force", by_key)
        self.assertNotIn("-z", by_key)


class TestExtractAppEvidence(unittest.TestCase):
    def test_vscode_cli_targets_find_user_bindings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            binary = root / "code"
            binary.write_text("#!/bin/sh\n", encoding="utf-8")
            config = root / "config"
            bindings = config / "Code" / "User" / "keybindings.json"
            bindings.parent.mkdir(parents=True)
            bindings.write_text(
                '[{"key":"ctrl+alt+r","command":"workbench.action.reloadWindow"}]',
                encoding="utf-8",
            )

            def fake_which(command: str) -> str | None:
                return {
                    "code": str(binary),
                    "/usr/bin/code": str(binary),
                    "man": "/usr/bin/man",
                }.get(command)

            with (
                mock.patch.object(se, "APP_DIRS", []),
                mock.patch.object(se, "XDG_CONFIG_HOME", config),
                mock.patch.object(se.shutil, "which", side_effect=fake_which),
                mock.patch.object(se, "pacman_files", return_value=["/usr/bin/code"]),
                mock.patch.object(
                    se, "pacman_owner", return_value="visual-studio-code-bin"
                ),
                mock.patch.object(se, "pacman_info", return_value={}),
                mock.patch.object(se, "run_quietly", return_value="") as run,
            ):
                for target in ("visual-studio-code-bin", "code"):
                    with (
                        self.subTest(target=target),
                        redirect_stdout(io.StringIO()) as out,
                    ):
                        run.reset_mock()
                        self.assertEqual(se.main([target, "--json"]), 0)
                        evidence = json.loads(out.getvalue())
                        self.assertEqual(evidence["package"], "visual-studio-code-bin")
                        self.assertEqual(evidence["command"], "code")
                        self.assertEqual(evidence["binary"], str(binary))
                        self.assertIn(f"config:{bindings}", evidence["sources_checked"])
                        self.assertIn("man:code", evidence["sources_checked"])
                        self.assertTrue(
                            any(
                                row["keys"] == "Ctrl+Alt+R"
                                and row["source"] == str(bindings)
                                for row in evidence["bindings"]
                            )
                        )
                        self.assertEqual(evidence["help"], "")
                        self.assertEqual(run.call_args_list[0].args[0], ["man", "code"])
                        self.assertEqual(run.call_count, 1)

    def test_package_launcher_routes_help_and_manual_to_resolved_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            binary = root / "demo"
            binary.write_bytes(b"\x7fELF")

            def fake_run(argv: list[str], **_options: object) -> str:
                return {
                    ("pacman", "-Qlq", "demo-bin"): "/usr/bin/demo\n",
                    ("pacman", "-Qoq", str(binary)): "demo-bin\n",
                    (str(binary), "--help"): "Keybindings\nCtrl+H  Show help",
                    ("man", "demo"): "Keybindings\nCtrl+M  Show menu",
                }.get(tuple(argv), "")

            with (
                mock.patch.object(se, "APP_DIRS", []),
                mock.patch.object(se, "XDG_CONFIG_HOME", root),
                mock.patch.object(
                    se.shutil,
                    "which",
                    side_effect={
                        "/usr/bin/demo": str(binary),
                        "man": "/usr/bin/man",
                        "pacman": "/usr/bin/pacman",
                    }.get,
                ),
                mock.patch.object(se, "run_quietly", side_effect=fake_run) as run,
            ):
                evidence = se.extract_app_evidence({"package": "demo-bin"})

            self.assertEqual(evidence["command"], "demo")
            self.assertEqual(evidence["binary"], str(binary))
            self.assertIn("Ctrl+H", evidence["help"])
            self.assertIn("Ctrl+M", evidence["manual"])
            self.assertEqual(
                [(row["keys"], row["kind"]) for row in evidence["bindings"]],
                [("Ctrl+H", "help"), ("Ctrl+M", "manual")],
            )
            run.assert_any_call([str(binary), "--help"], timeout=3, headless=True)

    def test_extract_app_evidence_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_bin = root / "demoapp"
            fake_bin.write_bytes(b"\x7fELF\x02\x01\x01\x00dummy")

            desktop = root / "demoapp.desktop"
            desktop.write_text(
                "[Desktop Entry]\nName=Demo App\nExec=demoapp %U\nStartupWMClass=demoapp\n",
                encoding="utf-8",
            )

            qml_file = root / "Main.qml"
            qml_file.write_text(
                'Shortcut { sequence: "Ctrl+N"; onActivated: newDocument() }\n',
                encoding="utf-8",
            )

            doc_dir = root / "doc"
            doc_dir.mkdir()
            readme = doc_dir / "README.md"
            readme.write_text(
                "# Demo App\n\n## Keyboard Shortcuts\n\n| Key | Action |\n| --- | --- |\n| Ctrl+R | Reload view |\n",
                encoding="utf-8",
            )

            cfg_dir = root / "config" / "demoapp"
            cfg_dir.mkdir(parents=True)
            cfg_file = cfg_dir / "config.toml"
            cfg_file.write_text(
                '[shortcuts]\n"Ctrl+Q" = "quit"\n"api_key" = "sk-1234567890abcdef1234"\n',
                encoding="utf-8",
            )

            def fake_run(argv, timeout=5, headless=False):
                if argv[:2] == ["pacman", "-Qoq"]:
                    return "demoapp-pkg\n"
                if argv[:2] == ["pacman", "-Qi"]:
                    return "Name : demoapp-pkg\nURL  : https://demoapp.example.org\n"
                if argv[:2] == ["pacman", "-Qlq"]:
                    return f"{qml_file}\n"
                if argv[:1] == [str(fake_bin)] and "--help" in argv:
                    return "OPTIONS:\n  --verbose  Verbose\n"
                if argv[:1] == ["man"]:
                    return "KEYBINDINGS\n  Ctrl+F   Find text\n"
                return ""

            with (
                mock.patch.object(se, "run_quietly", side_effect=fake_run),
                mock.patch.object(se, "XDG_CONFIG_HOME", root / "config"),
                mock.patch(
                    "shutil.which",
                    side_effect=lambda cmd: (
                        f"/usr/bin/{cmd}" if cmd in ("pacman", "man") else None
                    ),
                ),
            ):
                evidence = se.extract_app_evidence(
                    {
                        "command": "demoapp",
                        "binary": str(fake_bin),
                        "desktop": str(desktop),
                        "pluginDir": str(doc_dir),
                    }
                )

            expected_keys = {
                "package",
                "homepage",
                "command",
                "binary",
                "desktop",
                "bindings",
                "help",
                "manual",
                "docs",
                "sources_checked",
            }
            self.assertEqual(set(evidence.keys()), expected_keys)
            self.assertEqual(evidence["package"], "demoapp-pkg")
            self.assertEqual(evidence["homepage"], "https://demoapp.example.org")
            self.assertEqual(evidence["command"], "demoapp")
            self.assertEqual(evidence["binary"], str(fake_bin))
            self.assertEqual(evidence["desktop"], str(desktop))
            # --help had no keybinding hints, so it must be empty
            self.assertEqual(evidence["help"], "")
            self.assertIn("KEYBINDINGS", evidence["manual"])
            self.assertEqual(len(evidence["docs"]), 1)
            self.assertIn("Ctrl+R", evidence["docs"][0]["text"])

            by_key = {b["keys"]: b["action"] for b in evidence["bindings"]}
            self.assertEqual(by_key.get("Ctrl+N"), "New Document")
            self.assertEqual(by_key.get("Ctrl+R"), "Reload view")
            self.assertEqual(by_key.get("Ctrl+Q"), "Quit")
            self.assertEqual(by_key.get("Ctrl+F"), "Find text")
            self.assertFalse(
                any(
                    "--verbose" in b["keys"] or "api_key" in str(b)
                    for b in evidence["bindings"]
                )
            )
            self.assertTrue(evidence["sources_checked"])

    def test_cli_json_output(self):
        fake_evidence = {
            "package": "demo",
            "homepage": "https://example.org",
            "command": "demo",
            "binary": "/usr/bin/demo",
            "desktop": "",
            "bindings": [
                {
                    "keys": "Ctrl+Q",
                    "action": "Quit",
                    "source": "man:demo",
                    "kind": "manual",
                }
            ],
            "help": "",
            "manual": "",
            "docs": [],
            "sources_checked": ["man:demo"],
        }
        buf = io.StringIO()
        with (
            mock.patch.object(
                se, "extract_app_evidence", return_value=fake_evidence
            ) as m_extract,
            redirect_stdout(buf),
        ):
            rc = se.main(["demo", "--kind", "tui", "--package", "demo", "--json"])
        self.assertEqual(rc, 0)
        parsed = json.loads(buf.getvalue())
        self.assertEqual(parsed["package"], "demo")
        self.assertEqual(parsed["bindings"][0]["keys"], "Ctrl+Q")
        called_app = m_extract.call_args[0][0]
        self.assertEqual(called_app["kind"], "tui")
        self.assertEqual(called_app["package"], "demo")

    def test_web_app_skips_command_config_scan_and_man(self):
        with (
            mock.patch.object(se, "_discover_config_files") as m_cfg,
            mock.patch.object(se, "run_quietly") as m_run,
        ):
            evidence = se.extract_app_evidence(
                {
                    "key": "web:example.com",
                    "kind": "web",
                    "name": "Example",
                    "url": "https://example.com/",
                }
            )

        self.assertEqual(evidence["command"], "")
        self.assertEqual(evidence["homepage"], "https://example.com/")
        self.assertEqual(evidence["bindings"], [])
        m_cfg.assert_not_called()
        m_run.assert_not_called()

    def test_gui_app_skips_help_and_headless_clears_dbus(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_bin = Path(tmp) / "guiapp"
            fake_bin.write_bytes(b"\x7fELF\x02\x01\x01\x00dummy")
            called_argvs = []

            def fake_run(argv, timeout=5, headless=False):
                called_argvs.append(argv)
                return ""

            with (
                mock.patch.object(se, "run_quietly", side_effect=fake_run),
                mock.patch.object(se, "_discover_config_files", return_value=[]),
                mock.patch("shutil.which", return_value=None),
            ):
                se.extract_app_evidence(
                    {
                        "key": "app:guiapp",
                        "kind": "gui",
                        "command": "guiapp",
                        "binary": str(fake_bin),
                    }
                )

            self.assertFalse(any("--help" in argv for argv in called_argvs))

        fake_proc = mock.MagicMock()
        fake_proc.communicate.return_value = ("ok", "")
        with (
            mock.patch.dict(
                se.os.environ,
                {"DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/1000/bus"},
                clear=False,
            ),
            mock.patch.object(
                se.subprocess, "Popen", return_value=fake_proc
            ) as m_popen,
        ):
            out = se.run_quietly(["demo", "--help"], headless=True)

        self.assertEqual(out, "ok")
        passed_env = m_popen.call_args.kwargs["env"]
        self.assertEqual(passed_env["DBUS_SESSION_BUS_ADDRESS"], "")
        self.assertEqual(passed_env["DISPLAY"], "")
        self.assertEqual(passed_env["WAYLAND_DISPLAY"], "")
        self.assertEqual(passed_env["QT_QPA_PLATFORM"], "offscreen")


if __name__ == "__main__":
    unittest.main()
