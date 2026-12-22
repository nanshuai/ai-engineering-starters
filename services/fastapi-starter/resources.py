"""Named connection pools. Synchronous drivers also serve async callers via asyncio.to_thread."""

import asyncio
import os
from contextlib import ExitStack
from functools import wraps

import httpx


def make_async(fn):
    @wraps(fn)
    async def call(*args, **kwargs):
        return await asyncio.to_thread(fn, *args, **kwargs)

    return call


class AsyncView:
    def __init__(self, manager):
        self.manager = manager

    def __getattr__(self, name):
        return make_async(getattr(self.manager, name))


def sync_post(url, data, timeout=5):
    response = httpx.post(url, json=data, timeout=timeout)
    response.raise_for_status()
    return response.json()


class Pools:
    def __init__(self):
        self.pools = {}
        self.stack = ExitStack()

    def register_config(self, name, url):
        if name in self.pools:
            raise ValueError(f"Duplicate pool {name}")
        pool, close = self.connect(url)
        self.stack.callback(close)
        self.pools[name] = pool

    def get_pool(self, name):
        return self.pools[name]

    def close(self):
        self.stack.close()
        self.pools.clear()


class Database(Pools):
    def connect(self, url):
        from sqlalchemy import create_engine

        options = {}
        if url in ("sqlite://", "sqlite:///:memory:"):
            # Share one in-memory database across worker threads, one checkout at a time.
            from sqlalchemy.pool import QueuePool

            options.update(
                poolclass=QueuePool,
                pool_size=1,
                max_overflow=0,
                connect_args={"check_same_thread": False},
            )
        engine = create_engine(url, pool_pre_ping=True, **options)
        return engine, engine.dispose

    def _run(self, name, sql, params, mode):
        from sqlalchemy import text

        with self.get_pool(name).begin() as conn:
            result = (
                conn.execute(text(sql), params)
                if isinstance(params, dict)
                or (isinstance(params, list) and params and isinstance(params[0], dict))
                else conn.exec_driver_sql(sql, params)
            )
            if mode == "one":
                row = result.mappings().first()
                return dict(row) if row is not None else None
            if mode == "all":
                return [dict(row) for row in result.mappings()]
            return result.rowcount

    def query(self, name, sql, params=None):
        return self._run(name, sql, params, "all")

    def query_one(self, name, sql, params=None):
        return self._run(name, sql, params, "one")

    def execute(self, name, sql, params=None):
        return self._run(name, sql, params, "write")

    def execute_many(self, name, sql, rows):
        return self.execute(name, sql, list(rows)) if rows else 0


class Cache(Pools):
    def connect(self, url):
        import redis

        client = redis.Redis.from_url(
            url, decode_responses=True, socket_timeout=2, socket_connect_timeout=2
        )
        return client, client.close

    def check_connection(self, name):
        return self.get_pool(name).ping()

    def get(self, name, key):
        return self.get_pool(name).get(key)

    def set(self, name, key, value, ttl=None):
        return self.get_pool(name).set(key, value, ex=ttl)

    def delete(self, name, *keys):
        return self.get_pool(name).delete(*keys)

    def pipeline_get(self, name, keys):
        with self.get_pool(name).pipeline(transaction=False) as pipe:
            for key in keys:
                pipe.get(key)
            return pipe.execute()

    def pipeline_set(self, name, mapping, ttl=None):
        with self.get_pool(name).pipeline(transaction=False) as pipe:
            for key, value in mapping.items():
                pipe.set(key, value, ex=ttl)
            return pipe.execute()


class Graph(Pools):
    def connect(self, addresses):
        from nebula3.Config import Config
        from nebula3.gclient.net import ConnectionPool

        pool = ConnectionPool()
        hosts = [addr.rsplit(":", 1) for addr in addresses.split(",")]
        if not pool.init([(host, int(port)) for host, port in hosts], Config()):
            pool.close()
            raise ConnectionError("Nebula unavailable")
        return pool, pool.close

    def execute(self, name, statement):
        with self.get_pool(name).session_context(
            os.environ["NEBULA_USER"], os.environ["NEBULA_PASSWORD"]
        ) as session:
            result = session.execute(statement)
            if not result.is_succeeded():
                raise RuntimeError(result.error_msg())
            return result

    query = execute


def install(state, stack):
    for suffix, cls, variable in [
        ("db_manager", Database, "DATABASE_URL"),
        ("redis_unified", Cache, "REDIS_URL"),
        ("nebula_manager", Graph, "NEBULA_HOSTS"),
    ]:
        pools = cls()
        stack.callback(pools.close)
        for kind, manager in (("sync", pools), ("async", AsyncView(pools))):
            attr = f"redis_unified_{kind}_manager" if cls is Cache else f"{kind}_{suffix}"
            setattr(state, attr, manager)
        for key, value in os.environ.items():
            if value and (key == variable or key.startswith(variable + "__")):
                pools.register_config(key[len(variable) + 2 :].lower() or "default", value)
