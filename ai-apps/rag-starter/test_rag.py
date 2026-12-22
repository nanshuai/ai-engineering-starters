import json
import tempfile
import unittest
from pathlib import Path

from main import answer
from retrieval import Index, chunks, encoder


class TestRag(unittest.TestCase):
    def test_search(self):
        docs = Index(chunks(Path("docs")))
        self.assertEqual(docs.search("退票流程")[0]["source"], "refund.md")
        self.assertFalse(docs.search("天气预报"))
        self.assertFalse(answer("unknown", [], model=lambda _: 1 / 0)["sources"])
        self.assertIn("[1]", answer("改期", docs.search("改期"))["answer"])

    def test_no_candidates(self):
        from rerank import rerank

        self.assertEqual(rerank("query", [], None), [])

    def test_encoder(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "model.json"
            file.write_text(
                json.dumps({"format": "char-sum-v1", "vectors": {"a": [1, 0], "b": [1, 0]}})
            )
            index = Index([{"text": "a"}], encoder(file))
            self.assertEqual(index.search("b")[0]["score"], 1)
            self.assertFalse(index.search("z"))
