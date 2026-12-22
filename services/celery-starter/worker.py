import os
import sqlite3
from pathlib import Path

from celery import Celery
from jobs import Jobs


def clean(value):
    return " ".join(value.split()).casefold()


def store():
    return Jobs(os.getenv("JOBS_DB", str(Path(__file__).with_name("jobs.db"))))


app = Celery("cleanup", broker=os.getenv("CELERY_BROKER_URL", "memory://"))
app.conf.update(
    task_ignore_result=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_serializer="json",
    accept_content=["json"],
)


@app.task(
    autoretry_for=(sqlite3.OperationalError, TimeoutError),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def process(key):
    return store().run(key, clean)
