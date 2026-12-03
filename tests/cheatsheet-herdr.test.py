from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).parents[1] / "scripts" / "cheatsheet-herdr"
LOADER = importlib.machinery.SourceFileLoader("cheatsheet_herdr", str(SCRIPT))
SPEC = importlib.util.spec_from_loader(LOADER.name, LOADER)
if SPEC is None:
    raise RuntimeError("could not load cheatsheet-herdr")
MODULE = importlib.util.module_from_spec(SPEC)
LOADER.exec_module(MODULE)


def encode_varint(value: int) -> bytes:
    if value < 251:
        return bytes([value])
    return b"\xfb" + value.to_bytes(2, "little")


def encode_string(value: str) -> bytes:
    data = value.encode("utf-8")
    return encode_varint(len(data)) + data


def snapshot_frame(pane: str) -> bytes:
    snapshot = json.dumps({"focused_pane_id": pane}, separators=(",", ":"))
    payload = b"".join(
        [
            encode_varint(MODULE.ENDPOINT_CONTROL_TAG),
            encode_string(MODULE.SNAPSHOT_KIND),
            encode_string(snapshot),
        ]
    )
    return len(payload).to_bytes(4, "little") + payload


def surface_interest_frame(active: bool) -> bytes:
    request = json.dumps(
        {"method": "client_shell.surface.set", "params": {"active": active}},
        separators=(",", ":"),
    )
    payload = b"".join(
        [
            encode_varint(MODULE.ENDPOINT_REQUEST_TAG),
            encode_string("boot-1"),
            encode_string(request),
        ]
    )
    return len(payload).to_bytes(4, "little") + payload


class SnapshotStreamTest(unittest.TestCase):
    def test_reads_fragmented_stock_snapshot(self) -> None:
        stream = MODULE.SnapshotStream()
        frame = snapshot_frame("w4:p2")

        self.assertEqual(stream.feed(frame[:6]), [])
        self.assertEqual(stream.feed(frame[6:]), ["w4:p2"])

    def test_ignores_non_snapshot_endpoint_data(self) -> None:
        stream = MODULE.SnapshotStream()
        payload = b"".join(
            [
                encode_varint(MODULE.ENDPOINT_CONTROL_TAG),
                encode_string("endpoint.welcome.v1"),
                encode_string("{}"),
            ]
        )

        self.assertEqual(stream.feed(len(payload).to_bytes(4, "little") + payload), [])

    def test_reports_a_snapshot_without_a_focused_pane(self) -> None:
        stream = MODULE.SnapshotStream()
        snapshot = json.dumps({"focused_pane_id": None}, separators=(",", ":"))
        payload = b"".join(
            [
                encode_varint(MODULE.ENDPOINT_CONTROL_TAG),
                encode_string(MODULE.SNAPSHOT_KIND),
                encode_string(snapshot),
            ]
        )

        self.assertEqual(
            stream.feed(len(payload).to_bytes(4, "little") + payload), [None]
        )

    def test_keeps_order_for_successive_selections(self) -> None:
        stream = MODULE.SnapshotStream()

        self.assertEqual(
            stream.feed(snapshot_frame("w1:p1") + snapshot_frame("w2:p1")),
            ["w1:p1", "w2:p1"],
        )


class SurfaceInterestStreamTest(unittest.TestCase):
    def test_reads_a_fragmented_surface_deactivation(self) -> None:
        stream = MODULE.SurfaceInterestStream()
        frame = surface_interest_frame(False)

        self.assertEqual(stream.feed(frame[:7]), [])
        self.assertEqual(stream.feed(frame[7:]), [False])

    def test_reads_a_surface_reactivation(self) -> None:
        stream = MODULE.SurfaceInterestStream()

        self.assertEqual(stream.feed(surface_interest_frame(True)), [True])


class LaunchOptionsTest(unittest.TestCase):
    def test_explicit_sessions_and_remote_clients_are_not_observed(self) -> None:
        for arguments in (
            ["--session", "work"],
            ["--session=work"],
            ["--remote", "host"],
            ["--machine", "laptop"],
            ["server"],
            ["pane", "list"],
        ):
            with self.subTest(arguments=arguments):
                self.assertTrue(MODULE.unsupported_arguments(arguments))

    def test_normal_local_client_is_observed(self) -> None:
        self.assertFalse(MODULE.unsupported_arguments([]))

    def test_query_requires_both_process_identifiers(self) -> None:
        self.assertEqual(MODULE.main(["--pane-for-pid", "5"]), 2)
        self.assertEqual(MODULE.main(["--start-ticks", "9"]), 2)

    def test_runtime_directory_failure_uses_an_ordinary_herdr_launch(self) -> None:
        fallback = RuntimeError("passthrough")
        with (
            patch.object(
                MODULE,
                "client_socket_path",
                return_value=Path("/tmp/herdr-client.sock"),
            ),
            patch.object(MODULE, "upstream_available", return_value=True),
            patch.object(
                MODULE, "runtime_directory", side_effect=OSError("path too long")
            ),
            patch.object(
                MODULE, "exec_passthrough", side_effect=fallback
            ) as passthrough,
            self.assertRaisesRegex(RuntimeError, "passthrough"),
        ):
            MODULE.launch([])

        passthrough.assert_called_once_with("herdr", [])


if __name__ == "__main__":
    unittest.main()
