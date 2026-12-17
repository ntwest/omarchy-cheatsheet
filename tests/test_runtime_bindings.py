"""Collision cases for the runtime binding prototype."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from runtime_bindings import collides, parse_hyprctl_binds  # noqa: E402

BINDINGS = """bind
	flags:
	modmask: 76
	submap:
	key: U
	keycode: 0
	catchall: false
	description: User U
	dispatcher: HL.Dispatcher(exec_cmd)
	arg: 9

bind
	flags: ignore_mods
	modmask: 0
	submap:
	key: H
	keycode: 0
	catchall: false
	description: User any-mod H
	dispatcher: HL.Dispatcher(exec_cmd)
	arg: 12

bind
	flags:
	modmask: 77
	submap:
	key: Prior
	keycode: 0
	catchall: false
	description: Previous page
	dispatcher: HL.Dispatcher(exec_cmd)
	arg: 15
"""


class RuntimeCollisionTests(unittest.TestCase):
    def test_only_overlapping_default_chords_are_reserved(self) -> None:
        existing = parse_hyprctl_binds(BINDINGS)
        assert existing is not None
        for suffix, occupied in (
            ("U", True),
            ("SHIFT + U", False),
            ("H", True),
            ("SHIFT + H", True),
            ("SHIFT + PAGE_UP", True),
            ("PAGE_UP", False),
            ("K", False),
        ):
            with self.subTest(suffix=suffix):
                chord = "SUPER + CTRL + ALT + " + suffix
                self.assertEqual(
                    any(collides(chord, bind) for bind in existing), occupied
                )

    def test_unrecognized_bind_output_cannot_be_treated_as_empty(self) -> None:
        self.assertIsNone(parse_hyprctl_binds("unknown request"))
        self.assertIsNone(parse_hyprctl_binds("bind\n\tkey: U\n"))
        self.assertEqual(parse_hyprctl_binds("\n"), [])

    def test_legacy_bind_output_cannot_reveal_ignored_modifiers(self) -> None:
        legacy = "".join(
            line
            for line in BINDINGS.splitlines(keepends=True)
            if not line.startswith("\tflags:")
        ).replace("bind\n", "bindd\n")
        self.assertIsNone(parse_hyprctl_binds(legacy))
