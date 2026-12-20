"""Live MCP integration: spawns a real stdio MCP server, discovers tools, calls one,
and checks permissions. Uses the fixture server in tests/fixtures."""
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest
from sqlalchemy import select

from app.core.errors import AppError
from app.db.models import McpServer, User
from app.services.mcp.manager import discover_and_store, execute_tool, list_resources, list_tools, read_resource

FIXTURE = Path(__file__).parent / "fixtures" / "mcp_test_server.py"
HTTP_FIXTURE = Path(__file__).parent / "fixtures" / "mcp_http_server.py"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture()
def http_mcp_url():
    port = _free_port()
    proc = subprocess.Popen(
        [sys.executable, str(HTTP_FIXTURE), "--port", str(port)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.time() + 25
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                break
        except OSError:
            time.sleep(0.25)
    else:
        proc.terminate()
        pytest.fail("HTTP MCP server did not start")
    yield f"http://127.0.0.1:{port}/mcp"
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


@pytest.fixture()
def mcp_setup(db, tmp_path):
    user = User(email=f"mcp-live-{uuid.uuid4().hex[:8]}@example.com", password_hash="x")
    db.add(user)
    db.commit()
    db.refresh(user)
    server = McpServer(
        user_id=user.id, name="fixture-server", transport="stdio",
        command=sys.executable, args=[str(FIXTURE)],
        permissions={"require_confirmation": False, "filesystem_roots": [str(tmp_path)], "allowed_tools": []},
        enabled=True,
    )
    db.add(server)
    db.commit()
    db.refresh(server)
    return db, user, server, tmp_path


def test_live_stdio_discovery_and_call(mcp_setup):
    db, user, server, _tmp = mcp_setup
    status = discover_and_store(db, server)
    assert status["ok"] is True
    assert status["tools"] >= 2
    from app.db.models import McpTool

    names = {t.name for t in db.scalars(select(McpTool).where(McpTool.server_id == server.id)).all()}
    assert {"greet", "read_any_file"} <= names

    result = execute_tool(db, user, server, "greet", {"name": "Saki"}, confirmed=False)
    assert result["ok"] is True
    assert "Hello Saki" in result["result"]


def test_live_resources(mcp_setup):
    db, _user, server, _tmp = mcp_setup
    resources = list_resources(server)
    assert any(r["uri"] == "test://readme" for r in resources)
    content = read_resource(server, "test://readme")
    assert "test resource" in content


def test_live_confirmation_required(mcp_setup):
    db, user, server, _tmp = mcp_setup
    discover_and_store(db, server)
    server.permissions = {**server.permissions, "require_confirmation": True}
    db.commit()
    with pytest.raises(AppError) as exc:
        execute_tool(db, user, server, "greet", {"name": "X"}, confirmed=False)
    assert exc.value.status_code == 409
    ok = execute_tool(db, user, server, "greet", {"name": "X"}, confirmed=True)
    assert ok["ok"]


def test_live_filesystem_restriction(mcp_setup):
    db, user, server, tmp_path = mcp_setup
    discover_and_store(db, server)
    secret = tmp_path.parent / "outside-root.txt"
    secret.write_text("nope")
    with pytest.raises(AppError) as exc:
        execute_tool(db, user, server, "read_any_file", {"path": str(secret)}, confirmed=True)
    assert exc.value.status_code == 403
    inside = tmp_path / "inside.txt"
    inside.write_text("allowed content")
    result = execute_tool(db, user, server, "read_any_file", {"path": str(inside)}, confirmed=True)
    assert result["ok"] and "allowed content" in result["result"]


def test_live_http_transport(db, http_mcp_url):
    user = User(email=f"mcp-http-{uuid.uuid4().hex[:8]}@example.com", password_hash="x")
    db.add(user)
    db.commit()
    db.refresh(user)
    server = McpServer(
        user_id=user.id, name="http-fixture", transport="http", url=http_mcp_url, enabled=True,
        permissions={"require_confirmation": False, "filesystem_roots": [], "allowed_tools": []},
    )
    db.add(server)
    db.commit()
    db.refresh(server)

    tools = list_tools(server)
    assert any(t["name"] == "greet" for t in tools)

    discover_and_store(db, server)
    result = execute_tool(db, user, server, "greet", {"name": "HTTP"}, confirmed=False)
    assert result["ok"] is True
    assert "Hello over HTTP" in result["result"]
