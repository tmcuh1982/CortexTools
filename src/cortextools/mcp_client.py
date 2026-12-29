"""The application supplies the trusted stdio command, never the language model."""

import asyncio
import json
import os
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def call(
    command: Path,
    args: tuple[str, ...],
    name: str,
    arguments: dict[str, Any],
    *,
    allowed: frozenset[str] = frozenset(),
) -> dict[str, Any]:
    if name not in allowed or not command.is_absolute():
        raise PermissionError
    if len(json.dumps(arguments, allow_nan=False)) > 4096:
        raise ValueError
    params = StdioServerParameters(command=str(command), args=list(args), env={})
    async with asyncio.timeout(15):
        with await asyncio.to_thread(open, os.devnull, "w") as errors:
            async with (
                stdio_client(params, errlog=errors) as streams,
                ClientSession(*streams) as session,
            ):
                await session.initialize()
                listing = await session.list_tools()
                if sum(t.name == name for t in listing.tools) != 1:
                    raise PermissionError
                result = await session.call_tool(name, arguments=arguments)
                data = result.structuredContent
                if result.isError or data is None or len(json.dumps(data)) > 16384:
                    raise ValueError
                return data
