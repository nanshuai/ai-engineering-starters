import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agent import run
from fastapi.testclient import TestClient
from main import app
from tools_registry import invoke


class TestAgent(unittest.TestCase):
    def test_sessions(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "test.db"
            events = list(run("A102", db=db))
            self.assertEqual(events[0]["event"], "tool")
            self.assertIn("已发货", list(run("进度呢", db=db))[-1]["text"])
            self.assertIn("请提供", list(run("进度呢", session="other", db=db))[-1]["text"])
            with self.assertRaises(RuntimeError):
                list(run("A203", db=db, max_steps=1))
            with patch.dict("os.environ", {"SESSION_DB": str(db), "AGENT_LIVE": "0"}):
                stream = TestClient(app).post("/chat", json={"session": "web", "question": "A203"})
                self.assertIn("event: answer", stream.text)
                self.assertIn("待付款", stream.text)

    def test_tool_validation(self):
        self.assertRaises(ValueError, invoke, "unknown", "{}")
        self.assertRaises(ValueError, invoke, "lookup_order", '{"order_id":"bad"}')
