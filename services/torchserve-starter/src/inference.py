"""Request validation and cache policy, independent of the model server."""

import hashlib
import json

from .connections import get_redis_config
from .models import classifier, numeric


def parse(item, config, *, text=False):
    body = item.get("body")
    if body is None:
        body = item.get("data")
    if isinstance(body, (str, bytes, bytearray)):
        body = json.loads(body)
    rows = body.get("instances") if isinstance(body, dict) else None
    if not isinstance(rows, list) or not 1 <= len(rows) <= config["max_rows"]:
        raise ValueError("Invalid instances count")
    for row in rows:
        if text:
            if not isinstance(row, str) or not row.strip() or len(row) > 4096:
                raise ValueError("Expected nonempty text")
        elif (
            not isinstance(row, list)
            or len(row) != config["features"]
            or any(type(x) not in (int, float) or not -3.4e38 <= x <= 3.4e38 for x in row)
        ):
            raise ValueError("Expected fixed-size float32 rows")
    return rows


class Predictor:
    def __init__(self, path, gpu_id, config):
        self.text = path.with_name("task.json").exists()
        self.predict = (classifier if self.text else numeric)(path, gpu_id)
        self.ttl = config["cache_ttl"]
        self.cache = None
        if url := get_redis_config():
            import redis
            from redis.backoff import NoBackoff
            from redis.retry import Retry

            digest = hashlib.sha256()
            assets = [path]
            if self.text:
                assets.extend(path.with_name(k) for k in ("task.json", "tokenizer.json"))
            for asset in assets:
                with asset.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(chunk)
            self.prefix = f"{config['name']}:{digest.hexdigest()}:"
            self.cache = redis.Redis.from_url(
                url, socket_timeout=0.5, socket_connect_timeout=0.5, retry=Retry(NoBackoff(), 0)
            )
            self.cache_error = redis.RedisError

    def run(self, rows):
        status = "off"
        if self.cache is not None:
            key = self.prefix + hashlib.sha256(json.dumps(rows).encode()).hexdigest()
            status = "miss"
            try:
                hit = self.cache.get(key)
                if hit is not None:
                    values = json.loads(hit)
                    if isinstance(values, list) and len(values) == len(rows):
                        json.dumps(values, allow_nan=False)
                        return values, "hit"
            except (self.cache_error, ValueError):
                status = "unavailable"
        values = self.predict(rows)
        if not isinstance(values, list) or len(values) != len(rows):
            raise ValueError("Output size mismatch")
        payload = json.dumps(values, allow_nan=False)
        if status == "miss":
            try:
                self.cache.set(key, payload, ex=self.ttl)
            except self.cache_error:
                status = "unavailable"
        return values, status
