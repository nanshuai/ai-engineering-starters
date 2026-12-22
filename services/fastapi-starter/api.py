import time
import uuid
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator


def identifier():
    return "req_" + uuid.uuid4().hex


class BaseRequest(BaseModel):
    model_config = ConfigDict(extra="allow")
    request_id: str = Field(default_factory=identifier)
    timestamp: int = Field(default_factory=lambda: int(time.time()))
    client_ip: str | None = None
    user_agent: str | None = None

    @field_validator("request_id", "timestamp", mode="before")
    @classmethod
    def fill_empty(cls, value, info):
        return value or (identifier() if info.field_name == "request_id" else int(time.time()))


class BaseResponse(BaseModel):
    response_id: str = Field(default_factory=lambda: "resp_" + uuid.uuid4().hex)
    timestamp: int = Field(default_factory=lambda: int(time.time()))
    cost_time: float
    success: bool
    code: int
    message: str
    data: Any = None
    errors: list[dict] | None = None


def response(request, data=None, code=200, message="操作成功", errors=None):
    elapsed = (time.perf_counter() - request.state.started) * 1000
    return BaseResponse(
        cost_time=round(elapsed, 3),
        success=code == 200,
        code=code,
        message=message,
        data=data,
        errors=errors,
    )


class Echo(BaseRequest):
    text: str = Field(min_length=1, max_length=4096)


router = APIRouter()


@router.post("/echo")
async def echo(payload: Echo, request: Request) -> BaseResponse:
    return response(request, {"text": payload.text, "request_id": payload.request_id})
