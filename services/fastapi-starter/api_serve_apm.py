import argparse
import asyncio
import hmac
import os
from contextlib import ExitStack, asynccontextmanager
from pathlib import Path

import uvicorn
from api import router
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from http_layer import install_http
from pydantic import BaseModel, ConfigDict, Field
from resources import install
from runtime import log, register, settings


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1)
    prefix: str = Field(pattern=r"^(/[a-zA-Z0-9_-]+)+$")
    host: str = Field(min_length=1)
    port: int = Field(ge=1, le=65535)
    origins: list[str]
    heartbeat_seconds: int = Field(ge=0)
    require_key: bool


def build_app(host=None, port=None):
    values = settings(Path(__file__).parent)
    values["host"] = host if host is not None else os.getenv("HOST", values["host"])
    values["port"] = port if port is not None else os.getenv("PORT", values["port"])
    config = Settings.model_validate(values).model_dump()
    prefix = config["prefix"]
    key = os.getenv("API_KEY", "")
    if config["require_key"] and not key:
        raise ValueError("API_KEY required for stage/product")

    @asynccontextmanager
    async def lifespan(app):
        with ExitStack() as stack:
            install(app.state, stack)
            if config["heartbeat_seconds"]:
                from apscheduler.schedulers.asyncio import AsyncIOScheduler

                scheduler = AsyncIOScheduler()
                scheduler.add_job(
                    log,
                    "interval",
                    seconds=config["heartbeat_seconds"],
                    args=["heartbeat"],
                    max_instances=1,
                )
                scheduler.start()
                stack.callback(scheduler.shutdown, wait=False)
                app.state.scheduler_manager = scheduler
            await asyncio.to_thread(
                register, config["name"], "fastapi", prefix + "/metrics", config["port"]
            )
            try:
                yield
            finally:
                log("shutdown")

    app = FastAPI(title=config["name"], lifespan=lifespan)
    app.state.config = config
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config["origins"],
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Trace-Id"],
    )

    install_http(app, prefix)

    async def authorize(request: Request):
        if key and not hmac.compare_digest(
            request.headers.get("X-API-Key", "").encode(), key.encode()
        ):
            raise HTTPException(401, "身份验证失败")

    @app.get(prefix + "/health")
    async def health():
        return {"status": "ok"}

    app.include_router(router, prefix=prefix, dependencies=[Depends(authorize)])
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host")
    parser.add_argument("--port", type=int)
    app = build_app(**vars(parser.parse_args()))
    uvicorn.run(app, host=app.state.config["host"], port=app.state.config["port"], access_log=False)
