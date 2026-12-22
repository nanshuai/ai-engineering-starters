"""Install request tracing, error responses and per-app metrics."""

import re
import time
from contextvars import ContextVar

from api import identifier, response
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Histogram,
    generate_latest,
)
from runtime import log, logger
from starlette.exceptions import HTTPException as HTTPError

trace_id = ContextVar("trace_id", default="")


def install_http(app, prefix):
    registry = CollectorRegistry()
    duration = Histogram(
        "http_request_seconds", "Request latency", ["method", "route", "status"], registry=registry
    )

    @app.middleware("http")
    async def instrument(request: Request, call_next):
        request.state.started = time.perf_counter()
        trace = request.headers.get("x-trace-id", "")
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,80}", trace):
            trace = identifier()
        token = trace_id.set(trace)
        try:
            try:
                result = await call_next(request)
            except Exception:
                logger.exception("Unhandled error trace=%s", trace)
                result = failure(request, 500, 500, "服务器错误")
            elapsed = time.perf_counter() - request.state.started
            path = getattr(request.scope.get("route"), "path", "unmatched")
            duration.labels(request.method, path, str(result.status_code)).observe(elapsed)
            result.headers["X-Trace-Id"] = trace
            result.headers["X-Process-Time"] = str(round(elapsed, 6))
            log(
                "request",
                trace_id=trace,
                route=path,
                method=request.method,
                status=result.status_code,
                cost_ms=round(elapsed * 1000, 2),
            )
            return result
        finally:
            trace_id.reset(token)

    def failure(req, status, code, message, errors=None):
        body = response(req, code=code, message=message, errors=errors)
        return JSONResponse(body.model_dump(mode="json"), status_code=status)

    @app.exception_handler(RequestValidationError)
    async def invalid(req, exc):
        errors = [{k: e[k] for k in ("loc", "msg", "type")} for e in exc.errors()]
        return failure(req, 422, 1001, "数据验证失败", errors)

    @app.exception_handler(HTTPError)
    async def http_error(req, exc):
        code = {401: 1005, 403: 1006, 404: 1008, 429: 1007}.get(exc.status_code, exc.status_code)
        result = failure(req, exc.status_code, code, str(exc.detail))
        result.headers.update(exc.headers or {})
        return result

    @app.get(prefix + "/metrics", include_in_schema=False)
    async def metrics():
        return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)
