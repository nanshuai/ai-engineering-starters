import gc
import json
import tempfile
import unittest
from pathlib import Path

from main import build, evaluate, rank_of_positive, read, train


class RankTest(unittest.TestCase):
    def test_ties(self):
        self.assertEqual(rank_of_positive([1, 1, 0]), 2)
        self.assertEqual(rank_of_positive([4, 2, 3]), 1)

    def test_conflict(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "data.jsonl"
            path.write_text('{"query":"q","positive":"x","negatives":[" x"]}', encoding="utf8")
            self.assertRaises(ValueError, read, path)

    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            train(Path("data"), out, epochs=2)
            tok, model = build([], out / "best")
            metrics = evaluate(read(Path("data/valid.jsonl")), tok, model)
            del model
            gc.collect()  # Release Windows memory-mapped safetensors before cleanup.
            self.assertEqual(metrics["mrr"], json.loads((out / "report.json").read_text())["mrr"])
            self.assertTrue(0 < metrics["mrr"] <= 1)
