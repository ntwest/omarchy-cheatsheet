from __future__ import annotations

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from test_check_shortcuts import check_shortcuts


class ValidatorCharacterizationTests(unittest.TestCase):
    def test_findings_keep_field_section_and_row_order(self) -> None:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "app_wrong.json"
            path.write_text(
                json.dumps(
                    {
                        "key": "app:demo",
                        "name": "Demo",
                        "docsUrl": "http://example.org",
                        "source": "user",
                        "sections": [
                            42,
                            {"title": "", "shortcuts": [{"keys": "Ctrl+A"}]},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            findings = check_shortcuts.validate_file(path)

        self.assertEqual(
            [line.removeprefix(f"{path}: ") for line in findings],
            [
                "filename 'app_wrong.json' does not match sanitized key 'app_demo.json'",
                "'docsUrl' must be a valid https:// URL without whitespace or shell metacharacters, got 'http://example.org'",
                "'source' is 'user' so 'checked' must be a non-empty string",
                "section[0]: section must be a JSON object",
                "section[1]: 'title' must be a non-empty string",
                "section[1].shortcuts[0]: missing spaces around '+' in keys ('Ctrl+A'); use 'Ctrl + Key'",
                "section[1].shortcuts[0]: 'action' must be a non-empty string",
            ],
        )
