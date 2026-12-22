import unittest

from client import connect
from pydantic import AnyUrl


class ProtocolTest(unittest.IsolatedAsyncioTestCase):
    async def test_round_trip(self):
        async with connect() as session:
            self.assertIn(
                "search_guide", [tool.name for tool in (await session.list_tools()).tools]
            )
            result = await session.call_tool("search_guide", {"query": "退票"})
            self.assertFalse(result.isError)
            item = result.structuredContent["result"][0]
            self.assertEqual(item["id"], "refund")
            resource = await session.read_resource(AnyUrl(item["uri"]))
            self.assertEqual(resource.contents[0].text, item["text"])
            prompt = await session.get_prompt("support", {"question": "退票"})
            self.assertIn("退票", prompt.messages[0].content.text)
            for args in ({"query": " "}, {"query": "票", "limit": 11}):
                self.assertTrue((await session.call_tool("search_guide", args)).isError)
            empty = await session.call_tool("search_guide", {"query": "天气"})
            self.assertEqual(empty.structuredContent["result"], [])
