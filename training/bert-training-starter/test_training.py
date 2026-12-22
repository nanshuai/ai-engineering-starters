import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

from dataset import read_data, scores
from main import train


class BertTest(unittest.TestCase):
    def test_metrics(self):
        metrics = scores([0, 1], [1, 1], 2)
        self.assertAlmostEqual(metrics["macro_f1"], 1 / 3)
        self.assertEqual(metrics["accuracy"], 0.5)

    def test_overlap(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("train", "valid"):
                (Path(d) / f"{name}.jsonl").write_text(
                    '{"text":"a","label":"x"}\n{"text":"b","label":"y"}'
                )
            with self.assertRaisesRegex(ValueError, "duplicated"):
                read_data(d)

    def test_train_resume_and_export(self):
        with tempfile.TemporaryDirectory() as d:
            args = Namespace(
                data=Path("data"),
                output=Path(d),
                seed=42,
                pretrained=None,
                device="cpu",
                length=32,
                epochs=1,
                lr=None,
                batch_size=4,
                resume=False,
                no_export=True,
            )
            train(args)
            args.resume = True
            args.no_export = False
            args.epochs = 2
            train(args)
            task = json.loads((Path(d) / "bundle" / "task.json").read_text(encoding="utf8"))
            self.assertEqual(len(task["expected"]), 3)
            self.assertTrue((Path(d) / "bundle" / "model.onnx").is_file())
            args.length = 40
            with self.assertRaisesRegex(ValueError, "Resume"):
                train(args)
