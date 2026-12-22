"""Cross-platform build, offline smoke test and foreground launch."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def example(path):
    import torch

    class Score(torch.nn.Module):
        def forward(self, features):
            return features[:, 0] + 2 * features[:, 1]

    torch.jit.trace(Score(), torch.zeros(1, 2)).save(str(path))


def build(name, store, env):
    import ts
    import yaml

    store.mkdir(parents=True, exist_ok=True)
    metrics = Path(ts.__file__).parent / "configs" / "metrics.yaml"
    spec = yaml.safe_load(metrics.read_text(encoding="utf8"))
    gauges = spec["model_metrics"]["gauge"]
    for metric in ("preprocessTime", "inferenceTime", "postprocessTime"):
        gauges.append(dict(gauges[-1], name=metric, dimensions=list(gauges[-1]["dimensions"])))
    Path("metrics.yaml").write_text(yaml.safe_dump(spec, sort_keys=False), encoding="utf8")

    with tempfile.TemporaryDirectory() as tmp:
        files = Path(tmp) / "package"
        for source in Path("src").rglob("*"):
            if source.suffix in (".py", ".yaml"):
                dest = files / source
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, dest)
        model = Path(env["MODEL_FILE"])
        if str(model) == "example.pt" and not model.exists():
            model = Path(tmp) / "example.pt"
            example(model)
        if not model.is_file():
            raise FileNotFoundError(model)
        if model.with_name("task.json").exists():
            if model.suffix != ".onnx":
                raise ValueError("Text bundles require ONNX")
            for file in ("task.json", "tokenizer.json"):
                shutil.copyfile(model.with_name(file), files / file)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "model_archiver.model_packaging",
                "--model-name",
                name,
                "--version",
                env["MODEL_VERSION"],
                "--serialized-file",
                str(model),
                "--handler",
                "setup_handler.py",
                "--extra-files",
                str(files),
                "--export-path",
                str(store),
                "-f",
            ],
            check=True,
            env=dict(os.environ, TMPDIR=tmp, TEMP=tmp, TMP=tmp),
        )


def smoke(mar, name):
    from ts.metrics.metric_cache_yaml_impl import MetricsCacheYamlImpl
    from ts.model_loader import TsModelLoader

    cache = MetricsCacheYamlImpl(str(ROOT / "metrics.yaml"))
    cache.initialize_cache()
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(mar) as archive:
            archive.extractall(tmp)
        sys.path.insert(0, tmp)
        service = TsModelLoader().load(
            name, tmp, "setup_handler.py", batch_size=3, metrics_cache=cache
        )
        task = Path(tmp) / "task.json"
        if task.exists():
            info = json.loads(task.read_text(encoding="utf8"))
            result = service._entry_point(
                [{"body": {"instances": info["examples"]}}], service.context
            )
            if result != [{"code": 200, "predictions": info["expected"]}]:
                raise AssertionError(result)
            print("Text MAR smoke OK", result)
            return
        batch = [
            {"body": b'{"instances":[[1,2],[0,3]]}'},
            {"body": {}},
            {"data": {"instances": [[-1, 1]]}},
        ]
        results = service._entry_point(batch, service.context)
        if results != [
            {"code": 200, "predictions": [5, 6]},
            {"code": 400, "message": "Invalid instances"},
            {"code": 200, "predictions": [1]},
        ]:
            raise AssertionError(results)
        print("MAR smoke OK", results)


def main():
    os.chdir(ROOT)
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["build", "smoke", "start", "local"])
    args = parser.parse_args()
    pairs = [
        s.strip().split("=", 1)
        for s in Path("deploy.env").read_text(encoding="utf8").splitlines()
        if s.strip() and not s.lstrip().startswith("#")
    ]
    env = {k: os.getenv(k, v) for k, v in pairs}
    name = env["MODEL_NAME"]
    if not name.replace("-", "").replace("_", "").isalnum():
        raise ValueError("Invalid model name")
    store = Path(env["EXPORT_PATH"])
    mar = store / (name + ".mar")
    if args.action == "build":
        build(name, store, env)
    elif not mar.is_file():
        raise FileNotFoundError("Run python deploy.py build first")
    elif args.action == "smoke":
        smoke(mar, name)
    else:
        cmd = [
            sys.executable,
            "-m",
            "ts.model_server",
            "--start",
            "--model-store",
            str(store.resolve()),
            "--models",
            f"{name}={mar.name}",
            "--foreground",
            "--ncs",
        ]
        if args.action == "local":
            if os.getenv("ENV", "test") != "test":
                parser.error("local is only available in ENV=test")
            print("Local test only: token authentication disabled on loopback", flush=True)
            with tempfile.TemporaryDirectory() as tmp:
                config = Path(tmp) / "local.properties"
                config.write_text(
                    "inference_address=http://127.0.0.1:8080\n"
                    "management_address=http://127.0.0.1:8081\n"
                    "metrics_address=http://127.0.0.1:8082\n"
                    "grpc_inference_address=127.0.0.1\ngrpc_management_address=127.0.0.1\n"
                    "enable_model_api=false\ndefault_workers_per_model=1\n"
                    "metrics_mode=prometheus\nmetrics_config=metrics.yaml\n",
                    encoding="utf8",
                )
                subprocess.run(
                    cmd + ["--ts-config", str(config), "--disable-token-auth"], check=True
                )
        else:
            subprocess.run(cmd + ["--ts-config", env["TS_CONFIG"]], check=True)


if __name__ == "__main__":
    main()
