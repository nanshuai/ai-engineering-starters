"""Durable progress and cancellation for a single-host worker pool."""

import json
import sqlite3
from contextlib import closing


class Jobs:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS jobs(
                id TEXT PRIMARY KEY, payload TEXT NOT NULL,
                status TEXT DEFAULT 'queued', results TEXT DEFAULT '[]')""")

    def create(self, key, items):
        if not key or not items or not all(isinstance(s, str) for s in items):
            raise ValueError("Missing id or items")
        payload = json.dumps(items)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT OR IGNORE INTO jobs(id,payload) VALUES (?,?)", (key, payload))
            if db.execute("SELECT payload FROM jobs WHERE id=?", (key,)).fetchone()[0] != payload:
                raise ValueError("Job ID already belongs to a different request")

    def read(self, key):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute(
                "SELECT status,payload,results FROM jobs WHERE id=?", (key,)
            ).fetchone()
        if row is None:
            raise KeyError(key)
        return {
            "id": key,
            "status": row[0],
            "items": json.loads(row[1]),
            "results": json.loads(row[2]),
        }

    def cancel(self, key):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "UPDATE jobs SET status='cancelled' WHERE id=? AND status IN ('queued','running')",
                (key,),
            )
        return self.read(key)

    def run(self, key, transform):
        while True:
            job = self.read(key)
            if job["status"] in ("cancelled", "done"):
                return job
            results = job["results"]
            new = results + [transform(job["items"][len(results)])]
            state = "done" if len(new) == len(job["items"]) else "running"
            # Only commit if another delivery has not advanced or cancelled this job.
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute(
                    """UPDATE jobs SET status=?,results=? WHERE id=? AND results=?
                           AND status IN ('queued','running')""",
                    (state, json.dumps(new), key, json.dumps(results)),
                )
