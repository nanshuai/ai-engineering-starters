"""Only functions registered here are exposed to the model."""

from pydantic import BaseModel, ConfigDict, Field


class Order(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    order_id: str = Field(pattern=r"^A[0-9]{3}$")


def lookup(args: Order):
    """查询示例订单的配送状态。"""
    return {
        "order_id": args.order_id,
        "status": {"A102": "已发货", "A203": "待付款"}.get(args.order_id, "无记录"),
    }


TOOLS = {"lookup_order": (Order, lookup)}


def schemas():
    return [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": fn.__doc__,
                "parameters": model.model_json_schema(),
            },
        }
        for name, (model, fn) in TOOLS.items()
    ]


def invoke(name, raw):
    if name not in TOOLS:
        raise ValueError("Unknown tool")
    model, fn = TOOLS[name]
    return fn(model.model_validate_json(raw))
