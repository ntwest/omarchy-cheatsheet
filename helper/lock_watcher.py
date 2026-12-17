#!/usr/bin/env python3
"""Watch Hyprland's hyprland-lock-notify-v1 Wayland protocol for session locks.

When the compositor enters session lock, emit ``locked`` on stdout immediately
so HeldKeys.qml clears UI state and stops polling, and revoke the
compositor-side HeldKeys Lua lease directly over Hyprland's IPC socket.
"""

from __future__ import annotations

import os
import socket
import struct
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

LOCK_EXPRESSION = (
    "hl._ntwCheatSheetHeld and ("
    "hl._ntwCheatSheetHeld.lock and hl._ntwCheatSheetHeld.lock() "
    "or hl._ntwCheatSheetHeld.stop())"
)
WL_DISPLAY_ID = 1
WL_REGISTRY_ID = 2
WL_SYNC_INIT_ID = 3
LOCK_NOTIFIER_ID = 4
LOCK_NOTIFICATION_ID = 5
WL_SYNC_BOUND_ID = 6
VALID_REVOKE_REPLIES = frozenset({"locked", "stopped", "nil", "false"})


def wayland_socket_path() -> str | None:
    display = os.environ.get("WAYLAND_DISPLAY", "").strip()
    if not display:
        return None
    display_path = Path(display)
    if display_path.is_absolute():
        return str(display_path)
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR", "").strip()
    if not runtime_dir:
        return None
    return str(Path(runtime_dir) / display)


def hyprland_socket_path() -> str | None:
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR", "").strip()
    sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", "").strip()
    if not runtime_dir or not sig:
        return None
    return str(Path(runtime_dir) / "hypr" / sig / ".socket.sock")


def send_hyprland_ipc(
    command: str, sock_path: str | None = None, timeout: float = 1.0
) -> str | None:
    path = sock_path or hyprland_socket_path()
    if not path:
        return None
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect(path)
            sock.sendall(command.encode("utf-8"))
            chunks: list[bytes] = []
            while True:
                data = sock.recv(1024)
                if not data:
                    break
                chunks.append(data)
                if len(data) < 1024:
                    break
        return b"".join(chunks).decode("utf-8", "replace").strip()
    except OSError:
        return None


def revoke_held_keys_lease(
    sock_path: str | None = None, attempts: int = 3, retry_delay: float = 0.02
) -> bool:
    for attempt in range(max(1, attempts)):
        reply = send_hyprland_ipc(f"repl {LOCK_EXPRESSION}", sock_path=sock_path)
        if reply is not None and reply in VALID_REVOKE_REPLIES:
            return True
        if attempt + 1 < attempts and retry_delay > 0:
            time.sleep(retry_delay)
    return False


def _pack_string(value: str) -> bytes:
    raw = value.encode("utf-8") + b"\x00"
    pad = (-len(raw)) % 4
    return struct.pack("<I", len(raw)) + raw + (b"\x00" * pad)


def pack_message(obj_id: int, opcode: int, payload: bytes = b"") -> bytes:
    size = 8 + len(payload)
    return struct.pack("<II", obj_id, (size << 16) | opcode) + payload


def pack_registry_bind(
    registry_id: int, name: int, interface: str, version: int, new_id: int
) -> bytes:
    payload = (
        struct.pack("<I", name)
        + _pack_string(interface)
        + struct.pack("<II", version, new_id)
    )
    return pack_message(registry_id, 0, payload)


def parse_wayland_messages(buf: bytearray) -> list[tuple[int, int, bytes]]:
    messages: list[tuple[int, int, bytes]] = []
    while len(buf) >= 8:
        obj_id, size_op = struct.unpack_from("<II", buf, 0)
        size = size_op >> 16
        opcode = size_op & 0xFFFF
        if size < 8 or (size & 3) != 0:
            raise ValueError(f"Invalid Wayland message size: {size}")
        if len(buf) < size:
            break
        payload = bytes(buf[8:size])
        del buf[:size]
        messages.append((obj_id, opcode, payload))
    return messages


def parse_registry_global(payload: bytes) -> tuple[int, str, int] | None:
    if len(payload) < 12:
        return None
    name, slen = struct.unpack_from("<II", payload, 0)
    padded = (slen + 3) & ~3
    if slen == 0 or len(payload) < 8 + padded + 4:
        return None
    iface = payload[8 : 8 + slen - 1].decode("utf-8", "replace")
    version = struct.unpack_from("<I", payload, 8 + padded)[0]
    return name, iface, version


def run_watcher(
    sock: socket.socket,
    on_state: Callable[[str], None],
    on_lock: Callable[[], None],
) -> int:
    try:
        sock.sendall(
            pack_message(WL_DISPLAY_ID, 1, struct.pack("<I", WL_REGISTRY_ID))
            + pack_message(WL_DISPLAY_ID, 0, struct.pack("<I", WL_SYNC_INIT_ID))
        )

        buf = bytearray()
        notifier_global: tuple[int, int] | None = None
        bound = False

        while True:
            chunk = sock.recv(4096)
            if not chunk:
                return 1
            buf.extend(chunk)
            for obj_id, opcode, payload in parse_wayland_messages(buf):
                if obj_id == WL_DISPLAY_ID and opcode == 0:
                    return 1
                if obj_id == WL_REGISTRY_ID and opcode == 0:
                    entry = parse_registry_global(payload)
                    if entry is not None:
                        name, iface, version = entry
                        if iface == "hyprland_lock_notifier_v1":
                            notifier_global = (name, min(version, 1))
                elif obj_id == WL_SYNC_INIT_ID and opcode == 0:
                    if notifier_global is None:
                        return 2
                    name, version = notifier_global
                    sock.sendall(
                        pack_registry_bind(
                            WL_REGISTRY_ID,
                            name,
                            "hyprland_lock_notifier_v1",
                            version,
                            LOCK_NOTIFIER_ID,
                        )
                        + pack_message(
                            LOCK_NOTIFIER_ID, 1, struct.pack("<I", LOCK_NOTIFICATION_ID)
                        )
                        + pack_message(
                            WL_DISPLAY_ID, 0, struct.pack("<I", WL_SYNC_BOUND_ID)
                        )
                    )
                    bound = True
                elif obj_id == WL_SYNC_BOUND_ID and opcode == 0:
                    on_state("ready")
                elif bound and obj_id == LOCK_NOTIFICATION_ID:
                    if opcode == 0:
                        on_state("locked")
                        on_lock()
                    elif opcode == 1:
                        on_state("unlocked")
    finally:
        # Fail closed on every exit path (EOF, display error, missing global).
        on_lock()


def main() -> int:
    wl_path = wayland_socket_path()
    if not wl_path:
        revoke_held_keys_lease()
        return 1

    def emit_state(state: str) -> None:
        sys.stdout.write(f"{state}\n")
        sys.stdout.flush()

    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.connect(wl_path)
            return run_watcher(sock, emit_state, revoke_held_keys_lease)
    except (OSError, ValueError, KeyboardInterrupt):
        revoke_held_keys_lease()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
