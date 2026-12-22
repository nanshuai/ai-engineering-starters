"""Start the sibling server and open a real MCP session."""

import asyncio
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@asynccontextmanager
async def connect():
    params = StdioServerParameters(
        command=sys.executable, args=[str(Path(__file__).with_name("server.py").resolve())]
    )
    async with stdio_client(params) as streams, ClientSession(*streams) as session:
        await session.initialize()
        yield session


async def main(query):
    async with connect() as session:
        result = await session.call_tool("search_guide", {"query": query})
        if result.isError:
            raise RuntimeError(result.content)
        print(result.structuredContent["result"])


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "退票"))
