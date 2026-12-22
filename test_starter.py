"""Verify what users receive from a committed template."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from starter import ROOT, TEMPLATES, create


class ExportTest(unittest.TestCase):
    def test_license_and_layout(self):
        expected = subprocess.check_output(["git", "show", "HEAD:LICENSE"], cwd=ROOT)
        self.assertTrue(TEMPLATES)
        with tempfile.TemporaryDirectory() as tmp:
            for name in TEMPLATES:
                with self.subTest(name=name):
                    target = Path(tmp) / name
                    create(name, target)
                    self.assertEqual((target / "LICENSE").read_bytes(), expected)
                    self.assertTrue((target / "README.md").is_file())
                    self.assertTrue((target / "requirements.txt").is_file())
                    for script in target.rglob("*.sh"):
                        self.assertNotIn(b"\r\n", script.read_bytes())
                    self.assertRaises(FileExistsError, create, name, target)
