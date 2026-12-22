"""Read-only demo backend. Replace this module to use a real knowledge base."""

ARTICLES = {
    "refund": "退票申请可在订单详情中提交，提交前请确认手续费。",
    "change": "改签时选择新航班，再确认差价。",
    "baggage": "托运行李额度以订单展示的规则为准。",
}


def search(query: str, limit: int) -> list[dict[str, str]]:
    term = query.strip().casefold()
    if not term:
        raise ValueError("Empty query")
    return [
        {"id": key, "uri": f"guide://articles/{key}", "text": text}
        for key, text in ARTICLES.items()
        if term in key or term in text.casefold()
    ][:limit]


def read(article_id: str) -> str:
    if article_id not in ARTICLES:
        raise ValueError("Unknown article")
    return ARTICLES[article_id]
