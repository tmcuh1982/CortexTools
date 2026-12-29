"""Opt-in local stdio server. No HTTP, network tools or script execution."""

import argparse

from mcp.server.fastmcp import FastMCP

from . import calculate, get_datetime


def build(grants: frozenset[str]) -> FastMCP:
    server = FastMCP("CortexTools", log_level="ERROR")
    if "calculate" in grants:

        @server.tool(name="calculate")
        def arithmetic(expression: str) -> dict[str, str]:
            """Calculate a bounded decimal expression."""
            try:
                return {"value": calculate(expression)}
            except ValueError:
                return {"error": "invalid_expression"}

    if "get_datetime" in grants:

        @server.tool(name="get_datetime")
        def clock() -> dict[str, str]:
            """Return local time as an ISO timestamp with UTC offset."""
            return {"value": get_datetime().isoformat(timespec="seconds")}

    return server


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--allow", choices=("calculate", "get_datetime"), action="append", default=[]
    )
    build(frozenset(parser.parse_args().allow)).run(transport="stdio")


if __name__ == "__main__":
    main()
