import json
import tempfile
import unittest
from pathlib import Path

from main import load


class TestPipeline(unittest.TestCase):
    def test_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            src = out / "input.jsonl"

            def write(names):
                src.write_text(
                    "\n".join(
                        json.dumps({"seq": i, "id": "x", "name": n, "date": "2026-02-01"})
                        for i, n in enumerate(names, 1)
                    ),
                    encoding="utf8",
                )

            write(["a", "b", "c", " "])
            with self.assertRaises(ValueError):
                load(src, out, batch_size=2)
            write(["a", "b", "c", "  d   e "])
            self.assertEqual(load(src, out), {"processed": 2, "cursor": 4})
            dest = out / "2026-02-01.jsonl"
            self.assertEqual(json.loads(dest.read_text(encoding="utf8"))["name"], "d e")
            dest.write_text("", encoding="utf8")
            self.assertEqual(load(src, out)["processed"], 0)
            self.assertEqual(json.loads(dest.read_text(encoding="utf8"))["seq"], 4)
