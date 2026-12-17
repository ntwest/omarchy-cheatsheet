"""Unit tests for helper/lock_watcher.py."""

from __future__ import annotations

import socket
import struct
import tempfile
import threading
import unittest
from pathlib import Path

from helper import lock_watcher


def _pack_global(registry_id: int, name: int, interface: str, version: int) -> bytes:
    raw = interface.encode("utf-8") + b"\x00"
    pad = (-len(raw)) % 4
    payload = (
        struct.pack("<II", name, len(raw))
        + raw
        + (b"\x00" * pad)
        + struct.pack("<I", version)
    )
    return lock_watcher.pack_message(registry_id, 0, payload)


class LockWatcherTests(unittest.TestCase):
    def test_run_watcher_revokes_lease_on_locked_and_on_exit(self) -> None:
        client, server = socket.socketpair()
        states: list[str] = []
        lock_calls: list[int] = []

        def fake_compositor() -> None:
            try:
                req = server.recv(4096)
                msgs = lock_watcher.parse_wayland_messages(bytearray(req))
                self.assertIn(
                    (lock_watcher.WL_DISPLAY_ID, 1), [(m[0], m[1]) for m in msgs]
                )
                self.assertIn(
                    (lock_watcher.WL_DISPLAY_ID, 0), [(m[0], m[1]) for m in msgs]
                )

                server.sendall(
                    _pack_global(
                        lock_watcher.WL_REGISTRY_ID, 26, "hyprland_lock_notifier_v1", 1
                    )
                    + lock_watcher.pack_message(
                        lock_watcher.WL_SYNC_INIT_ID, 0, struct.pack("<I", 1)
                    )
                )

                req2 = server.recv(4096)
                msgs2 = lock_watcher.parse_wayland_messages(bytearray(req2))
                self.assertTrue(
                    any(
                        m[0] == lock_watcher.LOCK_NOTIFIER_ID and m[1] == 1
                        for m in msgs2
                    )
                )

                server.sendall(
                    lock_watcher.pack_message(
                        lock_watcher.WL_SYNC_BOUND_ID, 0, struct.pack("<I", 2)
                    )
                    + lock_watcher.pack_message(lock_watcher.LOCK_NOTIFICATION_ID, 0)
                    + lock_watcher.pack_message(lock_watcher.LOCK_NOTIFICATION_ID, 1)
                )
            finally:
                server.close()

        t = threading.Thread(target=fake_compositor, daemon=True)
        t.start()
        try:
            rc = lock_watcher.run_watcher(
                client,
                on_state=states.append,
                on_lock=lambda: lock_calls.append(1),
            )
        finally:
            client.close()
            t.join(timeout=2)

        self.assertEqual(rc, 1)
        self.assertEqual(states, ["ready", "locked", "unlocked"])
        # Once on locked event, once on EOF fail-closed finally.
        self.assertEqual(len(lock_calls), 2)

    def test_initial_locked_event_precedes_ready(self) -> None:
        client, server = socket.socketpair()
        states: list[str] = []
        lock_calls: list[int] = []

        def fake_compositor() -> None:
            try:
                server.recv(4096)
                server.sendall(
                    _pack_global(
                        lock_watcher.WL_REGISTRY_ID, 26, "hyprland_lock_notifier_v1", 1
                    )
                    + lock_watcher.pack_message(
                        lock_watcher.WL_SYNC_INIT_ID, 0, struct.pack("<I", 1)
                    )
                )
                server.recv(4096)
                # Hyprland sends locked before wl_callback.done when already locked.
                server.sendall(
                    lock_watcher.pack_message(lock_watcher.LOCK_NOTIFICATION_ID, 0)
                    + lock_watcher.pack_message(
                        lock_watcher.WL_SYNC_BOUND_ID, 0, struct.pack("<I", 2)
                    )
                )
            finally:
                server.close()

        t = threading.Thread(target=fake_compositor, daemon=True)
        t.start()
        try:
            rc = lock_watcher.run_watcher(
                client,
                on_state=states.append,
                on_lock=lambda: lock_calls.append(1),
            )
        finally:
            client.close()
            t.join(timeout=2)

        self.assertEqual(rc, 1)
        self.assertEqual(states, ["locked", "ready"])
        self.assertEqual(len(lock_calls), 2)

    def test_missing_notifier_global_exits_2_and_revokes(self) -> None:
        client, server = socket.socketpair()
        states: list[str] = []
        lock_calls: list[int] = []

        def fake_compositor() -> None:
            try:
                server.recv(4096)
                server.sendall(
                    lock_watcher.pack_message(
                        lock_watcher.WL_SYNC_INIT_ID, 0, struct.pack("<I", 1)
                    )
                )
            finally:
                server.close()

        t = threading.Thread(target=fake_compositor, daemon=True)
        t.start()
        try:
            rc = lock_watcher.run_watcher(
                client,
                on_state=states.append,
                on_lock=lambda: lock_calls.append(1),
            )
        finally:
            client.close()
            t.join(timeout=2)

        self.assertEqual(rc, 2)
        self.assertEqual(states, [])
        self.assertEqual(len(lock_calls), 1)

    def test_parse_wayland_messages_rejects_unaligned_size(self) -> None:
        buf = bytearray(struct.pack("<II", 1, (10 << 16) | 0) + b"\x00\x00")
        with self.assertRaises(ValueError):
            lock_watcher.parse_wayland_messages(buf)

    def test_revoke_held_keys_lease_validates_reply_and_retries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sock_path = Path(tmp) / "hypr.sock"
            received: list[bytes] = []

            srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            srv.bind(str(sock_path))
            srv.listen(2)

            def accept_twice() -> None:
                try:
                    for reply in (b"error: busy", b"locked"):
                        conn, _ = srv.accept()
                        try:
                            received.append(conn.recv(4096))
                            conn.sendall(reply)
                        finally:
                            conn.close()
                finally:
                    srv.close()

            t = threading.Thread(target=accept_twice, daemon=True)
            t.start()
            ok = lock_watcher.revoke_held_keys_lease(
                sock_path=str(sock_path), attempts=2, retry_delay=0.0
            )
            t.join(timeout=2)

            self.assertTrue(ok)
            self.assertEqual(len(received), 2)
            self.assertEqual(
                received[0], f"repl {lock_watcher.LOCK_EXPRESSION}".encode()
            )


if __name__ == "__main__":
    unittest.main()
