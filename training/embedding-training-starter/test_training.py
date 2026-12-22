import json
import tempfile
import unittest
from pathlib import Path

from main import train


class EmbeddingTest(unittest.TestCase):
    def test_train(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            train(Path("data"), out, epochs=3)
            model = json.loads((out / "vectors.json").read_text(encoding="utf8"))
            self.assertEqual(len(model["vectors"]["票"]), 32)
            report = json.loads((out / "report.json").read_text(encoding="utf8"))
            self.assertTrue(0 < report["mrr"] <= 1)
            self.assertGreaterEqual(report["recall@3"], report["recall@1"])
