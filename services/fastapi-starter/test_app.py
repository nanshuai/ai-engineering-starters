import asyncio
import os
import unittest
from unittest.mock import patch

from api_serve_apm import build_app
from fastapi.testclient import TestClient


class ServiceTest(unittest.TestCase):
    def test_service(self):
        with patch.dict(os.environ, {"ENV": "test", "API_KEY": "sample"}, clear=True):
            app = build_app()
            with TestClient(app) as client:
                url = "/starter/echo"
                self.assertEqual(client.post(url, json={"text": "x"}).status_code, 401)
                client.headers.update({"X-API-Key": "sample", "X-Trace-Id": "demo"})
                r = client.post(url, json={"text": "你好"})
                self.assertEqual(r.headers["X-Trace-Id"], "demo")
                self.assertEqual(r.json()["data"]["text"], "你好")
                self.assertEqual(client.post(url, json={}).json()["code"], 1001)
                self.assertEqual(client.get("/missing").json()["code"], 1008)
                self.assertIn("http_request_seconds_count", client.get("/starter/metrics").text)
                self.assertEqual(client.get("/starter/health").status_code, 200)
                db = app.state.sync_db_manager
                db.register_config("local", "sqlite://")
                db.execute("local", "create table t(id integer)")
                db.execute_many("local", "insert into t values (:id)", [{"id": 1}, {"id": 2}])
                self.assertEqual(len(db.query("local", "select * from t")), 2)
                result = asyncio.run(
                    app.state.async_db_manager.query_one("local", "select count(*) as n from t")
                )
                self.assertEqual(result, {"n": 2})
            self.assertFalse(db.pools)

    def test_app_isolation(self):
        with patch.dict(os.environ, {"ENV": "test"}, clear=True):
            one, two = build_app(port=8100), build_app(port=8200)
            with TestClient(one) as first, TestClient(two) as second:
                first.get("/starter/health")
                self.assertNotIn('route="/starter/health"', second.get("/starter/metrics").text)
                self.assertIsNot(one.state.sync_db_manager, two.state.sync_db_manager)
                self.assertEqual(one.state.config["port"], 8100)
            self.assertRaises(ValueError, build_app, port=70000)

    def test_product(self):
        with patch.dict(os.environ, {"ENV": "product"}, clear=True):
            self.assertRaises(ValueError, build_app)
