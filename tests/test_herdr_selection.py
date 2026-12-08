from __future__ import annotations

import sys
from pathlib import Path
from subprocess import CompletedProcess
from unittest import TestCase
from unittest.mock import patch

HELPER_DIR = Path(__file__).resolve().parent.parent / "helper"
if str(HELPER_DIR) not in sys.path:
    sys.path.insert(0, str(HELPER_DIR))

import shortcuts  # noqa: E402


class HerdrSelectionTest(TestCase):
    def test_server_fallback_marks_multiple_clients(self) -> None:
        client: shortcuts.HerdrClient = {
            "pid": 7,
            "session": "work",
            "start": "100",
            "config_home": "/config",
            "observer": False,
            "executable": "herdr",
        }
        with (
            patch.object(
                shortcuts.subprocess, "run", side_effect=FileNotFoundError("helper")
            ),
            patch.object(shortcuts, "herdr_client_in_window", return_value=client),
            patch.object(shortcuts, "herdr_observer_pane", return_value=None),
            patch.object(shortcuts, "herdr_supports_client_get", return_value=False),
            patch.object(shortcuts, "session_focused_pane", return_value="w3:p1"),
            patch.object(shortcuts, "herdr_client_connection_count", return_value=2),
        ):
            command = shortcuts.herdr_pane_command({"pid": 42, "address": "0xwin"})
        self.assertEqual(
            command,
            ["herdr", "--session", "work", "pane", "process-info", "--pane", "w3:p1"],
        )
        self.assertEqual(shortcuts.herdr_pane_source, "server")
        self.assertTrue(shortcuts.herdr_multiple_clients)

    def test_observer_pane_is_exact(self) -> None:
        client: shortcuts.HerdrClient = {
            "pid": 7,
            "session": "work",
            "start": "100",
            "config_home": "/config",
            "observer": True,
            "executable": "herdr",
        }
        with (
            patch.object(
                shortcuts.subprocess, "run", side_effect=FileNotFoundError("helper")
            ),
            patch.object(shortcuts, "herdr_client_in_window", return_value=client),
            patch.object(shortcuts, "herdr_observer_pane", return_value="w3:p1"),
        ):
            command = shortcuts.herdr_pane_command({"pid": 42, "address": "0xwin"})
        self.assertEqual(
            command,
            ["herdr", "--session", "work", "pane", "process-info", "--pane", "w3:p1"],
        )
        self.assertEqual(shortcuts.herdr_pane_source, "exact")

    def test_connection_count_accepts_spaces_and_rejects_a_suffix(self) -> None:
        client: shortcuts.HerdrClient = {
            "pid": 7,
            "session": "work",
            "start": "100",
            "config_home": "/config space",
            "observer": False,
            "executable": "herdr",
        }
        socket = "/config space/herdr/sessions/work/herdr-client.sock"
        output = "\n".join(
            (
                f"u_str 0 0 {socket} 101 * 102",
                "u_str 0 0 /config space/herdr/sessions/work/herdr-client.sock-old 103 * 104",
                f"u_str ESTAB 0 0 {socket} 105 * 106",
            )
        )
        with patch.object(
            shortcuts.subprocess, "run", return_value=CompletedProcess([], 0, output)
        ):
            self.assertEqual(shortcuts.herdr_client_connection_count(client), 2)
