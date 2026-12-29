import asyncio
import sys
from pathlib import Path

import pytest

pytest.importorskip("mcp")
from cortextools.mcp_client import call


def test_stdio():
    server = (
        Path(sys.executable),
        ("-m", "cortextools.mcp_server", "--allow", "calculate"),
    )
    with pytest.raises(PermissionError):
        asyncio.run(call(*server, "calculate", {"expression": "42"}))
    assert asyncio.run(
        call(
            *server,
            "calculate",
            {"expression": "6*7"},
            allowed=frozenset({"calculate"}),
        )
    ) == {"value": "42"}
