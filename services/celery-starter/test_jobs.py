import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from celery.contrib.testing.worker import start_worker
from worker import app, clean, process, store


class TestJobs(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        env = patch.dict(os.environ, {"JOBS_DB": str(Path(d.name) / "jobs.db")})
        env.start()
        self.addCleanup(env.stop)
        self.jobs = store()
        self.jobs.create("1", ["  ONE ", "Two"])

    def test_resume_cancel(self):
        def interrupt(x):
            if x == "Two":
                raise TimeoutError
            return clean(x)

        self.assertRaises(TimeoutError, self.jobs.run, "1", interrupt)
        self.assertEqual(self.jobs.read("1")["results"], ["one"])
        self.jobs.cancel("1")
        self.assertEqual(process.apply(args=("1",), throw=True).result["status"], "cancelled")

    def test_idempotency(self):
        self.assertRaises(ValueError, self.jobs.create, "1", ["other"])
        for _ in range(2):
            self.assertEqual(
                process.apply(args=("1",), throw=True).result["results"], ["one", "two"]
            )

    def test_delivery(self):
        import time

        if app.conf.broker_url != "memory://":
            self.skipTest("Only test the isolated in-memory transport")
        with start_worker(app, perform_ping_check=False, pool="solo", shutdown_timeout=8):
            process.delay("1")
            for _ in range(50):
                if self.jobs.read("1")["status"] == "done":
                    break
                time.sleep(0.1)
            self.assertEqual(self.jobs.read("1")["results"], ["one", "two"])
