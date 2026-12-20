"""Streamable HTTP MCP server used by tests/test_mcp_live.py."""
import argparse

from mcp.server.mcpserver import MCPServer

mcp = MCPServer("svg-studio-http-test-server")


@mcp.tool()
def greet(name: str) -> str:
    """Say hello over HTTP."""
    return f"Hello over HTTP, {name}!"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    mcp.run(transport="streamable-http", port=args.port)
