"""Test the actual HTTP MCP transport, image blocks and reconnect persistence."""

import asyncio
import json
import sys
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


def local_http_client(**kwargs):
    return httpx.AsyncClient(**kwargs, trust_env=False)


async def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/mcp"
    async with streamablehttp_client(url, httpx_client_factory=local_http_client) as (
        read,
        write,
        _,
    ):
        async with ClientSession(read, write) as session:
            await session.initialize()
            names = {t.name for t in (await session.list_tools()).tools}
            assert names == {
                "screenshot",
                "click",
                "move",
                "drag",
                "scroll",
                "key_press",
                "key_down",
                "key_up",
                "wait",
            }, names
            first = await session.call_tool("screenshot", {})
            assert not first.isError and any(
                c.type == "image" for c in first.content
            ), first
            invalid = await session.call_tool("click", {"x": -1, "y": 10})
            assert invalid.isError, "out-of-bounds input accepted"
            shortcut = await session.call_tool("key_press", {"keys": "Control+Shift+j"})
            assert shortcut.isError, "devtools shortcut accepted"
            valid = await session.call_tool("move", {"x": 20, "y": 20})
            assert not valid.isError, valid
    async with streamablehttp_client(url, httpx_client_factory=local_http_client) as (
        read,
        write,
        _,
    ):
        async with ClientSession(read, write) as session:
            await session.initialize()
            last = await session.call_tool("screenshot", {})
            assert not last.isError and any(c.type == "image" for c in last.content)
    print(
        json.dumps(
            {
                "transport": "streamable-http",
                "tools": sorted(names),
                "image": True,
                "invalid_input_rejected": True,
                "browser_shortcut_rejected": True,
                "reconnect": True,
            }
        )
    )


asyncio.run(main())
