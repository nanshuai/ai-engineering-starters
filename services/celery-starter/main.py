import argparse
import json
import os
from uuid import uuid4

from worker import process, store


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "action",
        nargs="?",
        default="demo",
        choices=["demo", "submit", "status", "cancel", "resume"],
    )
    p.add_argument("--id")
    p.add_argument("--items", nargs="+", default=["  Hello   World ", "  北京  酒店 "])
    a = p.parse_args()
    if a.action in {"cancel", "status", "resume"} and not a.id:
        p.error("--id required")
    if a.action in {"submit", "resume"} and not os.getenv("CELERY_BROKER_URL"):
        p.error("Set CELERY_BROKER_URL for a separate worker")
    key = a.id or uuid4().hex
    jobs = store()
    if a.action in {"submit", "demo"}:
        jobs.create(key, a.items)
    if a.action == "demo":
        process.apply(args=(key,), throw=True)
    elif a.action == "cancel":
        jobs.cancel(key)
    elif a.action in {"submit", "resume"}:
        if jobs.read(key)["status"] in {"queued", "running"}:
            print("job_id", key, flush=True)
            process.delay(key)
    job = jobs.read(key)
    job["total"] = len(job.pop("items"))
    job["completed"] = len(job["results"])
    print(json.dumps(job, ensure_ascii=False))


if __name__ == "__main__":
    main()
