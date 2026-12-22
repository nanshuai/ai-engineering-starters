"""Test each template in its own working directory, with optional interpreter overrides."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from starter import TEMPLATES


def execute(name, *args, extra=None):
    folder = TEMPLATES[name]
    python = os.getenv("PYTHON_" + name.upper().replace("-", "_"), sys.executable)
    env = dict(
        os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", ENV="test", HF_HUB_OFFLINE="1"
    )
    for key in (
        "MONITOR_URL",
        "DATABASE_URL",
        "REDIS_URL",
        "CELERY_BROKER_URL",
        "LLM_API_KEY",
        "MODEL_FILE",
        "MODEL_NAME",
        "EXPORT_PATH",
        "AGENT_LIVE",
    ):
        env.pop(key, None)
    env.update(extra or {})
    print(f"--> {name}", flush=True)
    return subprocess.run(
        [python, *args], cwd=folder, env=env, check=True, stdout=subprocess.PIPE, encoding="utf8"
    ).stdout


def integration():
    with tempfile.TemporaryDirectory() as temp:
        tmp = Path(temp)
        demo = {
            "EXPORT_PATH": str(tmp / "mar"),
            "MODEL_NAME": "starter",
            "MODEL_FILE": "example.pt",
        }
        execute("torchserve", "deploy.py", "build", extra=demo)
        print(execute("torchserve", "deploy.py", "smoke", extra=demo))
        execute("bert-training", "main.py", "--output", tmp / "bert", "--epochs", "10")
        model = {
            "MODEL_FILE": str(tmp / "bert" / "bundle" / "model.onnx"),
            "MODEL_NAME": "intent",
            "EXPORT_PATH": str(tmp / "mar"),
        }
        execute("torchserve", "deploy.py", "build", extra=model)
        print(execute("torchserve", "deploy.py", "smoke", extra=model))
        execute("embedding-training", "main.py", "--output", tmp / "embedding")
        result = json.loads(
            execute("rag", "main.py", "--vectors", tmp / "embedding" / "vectors.json")
        )
        if result["sources"][0]["source"] != "refund.md":
            raise AssertionError(result)
        print("Embedding -> RAG OK")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("names", nargs="*", help="Run selected templates, defaults to all nine")
    p.add_argument("--integration", action="store_true")
    args = p.parse_args()
    for name in args.names or sorted(TEMPLATES):
        if name not in TEMPLATES:
            p.error(f"Unknown template: {name}")
        execute(name, "-m", "unittest", "-q")
    if args.integration:
        integration()
