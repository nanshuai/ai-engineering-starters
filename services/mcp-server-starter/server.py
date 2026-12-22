"""MCP over stdio. Leave stdout to the transport."""

from typing import Annotated

import catalog
from mcp.server.fastmcp import FastMCP
from pydantic import Field

mcp = FastMCP("travel-guide")


@mcp.tool()
def search_guide(
    query: Annotated[str, Field(min_length=1, max_length=100)],
    limit: Annotated[int, Field(ge=1, le=10)] = 3,
) -> list[dict[str, str]]:
    """按关键词查找示例出行指南，返回正文和可读取的资源地址。"""
    return catalog.search(query, limit)


@mcp.resource("guide://articles/{article_id}")
def article(article_id: str) -> str:
    """根据查询结果中的资源地址读取正文。"""
    return catalog.read(article_id)


@mcp.prompt()
def support(question: str) -> str:
    """为只读问答提供提示词。"""
    return f"先用 search_guide 搜索关键词，再根据资料回答并标注来源。没有依据时请说明。问题：{question}"


if __name__ == "__main__":
    mcp.run(transport="stdio")
