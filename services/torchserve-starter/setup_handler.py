import os
import time
from contextlib import contextmanager
from pathlib import Path

from src import inference, runtime


class SetupHandler:
    def initialize(self, context):
        root = Path(context.system_properties["model_dir"])
        self.config = runtime.settings(root / "src")
        path = root / context.manifest["model"]["serializedFile"]
        self.model = inference.Predictor(path, context.system_properties.get("gpu_id"), self.config)
        runtime.register(
            context.model_name,
            "torch",
            self.config["metrics_path"],
            os.getenv("METRICS_PORT", self.config["metrics_port"]),
        )
        self.initialized = True

    @contextmanager
    def timer(self, context, metric):
        start = time.perf_counter()
        try:
            yield
        finally:
            if context.metrics is not None:
                context.metrics.add_time(metric, (time.perf_counter() - start) * 1000, None, "ms")

    def handle(self, data, context):
        started = time.perf_counter()
        results = [None] * len(data)
        ranges = []
        rows = []
        cache = "off"
        with self.timer(context, "preprocessTime"):
            for index, item in enumerate(data):
                try:
                    batch = inference.parse(item, self.config, text=self.model.text)
                except (ValueError, TypeError):
                    results[index] = {"code": 400, "message": "Invalid instances"}
                    if context.request_processor:
                        context.set_response_status(400, "Bad Request", idx=index)
                    continue
                ranges.append((index, len(rows), len(rows) + len(batch)))
                rows.extend(batch)
        if rows:
            with self.timer(context, "inferenceTime"):
                predictions, cache = self.model.run(rows)
            with self.timer(context, "postprocessTime"):
                for index, start, stop in ranges:
                    results[index] = {"code": 200, "predictions": predictions[start:stop]}
        for index, result in enumerate(results):
            runtime.log(
                "prediction",
                request_id=context.get_request_id(index),
                code=result["code"],
                cache=cache if result["code"] == 200 else "off",
                batch_ms=round((time.perf_counter() - started) * 1000, 2),
            )
        return results
