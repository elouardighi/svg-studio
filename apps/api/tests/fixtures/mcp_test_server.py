"""A tiny stdio MCP server used by tests/test_mcp_live.py."""
try:  # MCP SDK 2.x
    from mcp.server.mcpserver import MCPServer

    mcp = MCPServer("svg-studio-test-server")
except ImportError:  # MCP SDK 1.x
    from mcp.server.fastmcp import FastMCP

    mcp = FastMCP("svg-studio-test-server")


@mcp.tool()
def greet(name: str) -> str:
    """Say hello to someone."""
    return f"Hello {name}!"


@mcp.tool()
def read_any_file(path: str) -> str:
    """Read a file from disk (used to test filesystem restrictions)."""
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


@mcp.resource("test://readme")
def readme() -> str:
    """A test resource."""
    return "This is a test resource from the MCP fixture server."


if __name__ == "__main__":
    mcp.run()
