"""Deployment environment, structured logs and optional metrics registration."""

import json
import logging
import os
import socket
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import yaml


def environment():
    info = {k: os.getenv(k, "") for k in ("PLATFORM", "UK", "GROUP", "IP", "TYPE", "PORT")}
    info["ENV"] = os.getenv("ENV", "test")
    info["IP"] = info["IP"] or socket.gethostname()
    return info


def settings(base):
    env = environment()["ENV"]
    if env not in ("test", "stage", "product"):
        raise ValueError("ENV must be test, stage or product")
    values = {}
    for path in sorted((Path(base) / "configs" / env).glob("*.yaml")):
        values.update(yaml.safe_load(path.read_text(encoding="utf8")) or {})
    if not values:
        raise ValueError(f"No configuration for {env}")
    return values


logger = logging.getLogger("starter")
logger.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())
if not logger.handlers:
    logger.addHandler(logging.StreamHandler())
logger.propagate = False


def log(event, **fields):
    logger.info(
        json.dumps(
            dict(
                time=datetime.now(timezone.utc).isoformat(), event=event, **environment(), **fields
            ),
            ensure_ascii=False,
        )
    )


def register(name, framework, path, port):
    payload = dict(
        project_name=name, framework=framework, path=path, metrics_port=int(port), **environment()
    )
    log("startup", project=name, metrics=path, port=port)
    url = os.getenv("MONITOR_URL")
    if not url or payload["ENV"] == "test" or payload["TYPE"].lower() == "jean":
        return False
    try:
        request = urllib.request.Request(
            url, json.dumps(payload).encode(), {"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(request, timeout=2) as response:
            return 200 <= response.status < 300
    except (OSError, ValueError):
        logger.warning("Metrics registration failed")
        return False
