"""Append-only event feed -> transactional materialized view -> daily JSONL snapshots."""

import argparse
import json
import sqlite3
from contextlib import closing
from datetime import date
from itertools import islice
from pathlib import Path


def extract(path):
    previous = 0
    with path.open(encoding="utf8") as source:
        for number, line in enumerate(source, 1):
            row = json.loads(line)
            if type(row["seq"]) is not int or row["seq"] <= previous:
                raise ValueError(f"Out-of-order sequence on line {number}")
            previous = row["seq"]
            yield row


def clean(row):
    day = date.fromisoformat(row["date"]).isoformat()
    key = row["id"].strip()
    name = " ".join(row["name"].split())
    if not key or not name:
        raise ValueError(f"Empty field at seq {row['seq']}")
    return (day, key, name, row["seq"])


def load(source, output, batch_size=100):
    if batch_size < 1:
        raise ValueError("Batch size must be positive")
    output.mkdir(exist_ok=True, parents=True)
    with closing(sqlite3.connect(output / "pipeline.db")) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS hotels(
            day TEXT,id TEXT,name TEXT,seq INTEGER,PRIMARY KEY(day,id))""")
        db.execute("CREATE TABLE IF NOT EXISTS cursor(seq INTEGER PRIMARY KEY CHECK(seq>=0))")
        start = db.execute("SELECT COALESCE(MAX(seq),0) FROM cursor").fetchone()[0]
        rows = (row for row in extract(source) if row["seq"] > start)
        count = 0
        while batch := list(islice(rows, batch_size)):
            with db:
                db.executemany(
                    """INSERT INTO hotels VALUES(?,?,?,?)
                     ON CONFLICT(day,id) DO UPDATE SET name=excluded.name,seq=excluded.seq
                     WHERE excluded.seq>hotels.seq""",
                    map(clean, batch),
                )
                db.execute("DELETE FROM cursor")
                db.execute("INSERT INTO cursor VALUES(?)", (batch[-1]["seq"],))
            count += len(batch)
        # Recreate snapshots even on a no-op run to recover from a failed file export.
        db.row_factory = sqlite3.Row
        for (day,) in db.execute("SELECT DISTINCT day FROM hotels"):
            dest = output / f"{day}.jsonl"
            temp = dest.with_suffix(".tmp")
            with temp.open("w", encoding="utf8") as file:
                for row in db.execute(
                    "SELECT day AS date,id,name,seq FROM hotels WHERE day=? ORDER BY id", (day,)
                ):
                    print(json.dumps(dict(row), ensure_ascii=False), file=file)
            temp.replace(dest)
        return {
            "processed": count,
            "cursor": db.execute("SELECT COALESCE(MAX(seq),0) FROM cursor").fetchone()[0],
        }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, default=Path("events.jsonl"))
    p.add_argument("--output", type=Path, default=Path("output"))
    p.add_argument("--batch-size", type=int, default=100)
    args = p.parse_args()
    print(load(args.source, args.output, args.batch_size))
