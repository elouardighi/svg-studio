"""MCP permission and validation tests (no live MCP server needed)."""
import pytest

from app.core.errors import AppError
from app.db.models import McpServer, McpTool, User
from app.services.mcp.manager import (
    _check_filesystem,
    execute_tool,
    validate_arguments,
)


def test_validate_arguments_schema():
    schema = {
        "type": "object",
        "properties": {"path": {"type": "string"}, "limit": {"type": "integer"}, "mode": {"type": "string", "enum": ["read", "write"]}},
        "required": ["path"],
    }
    assert validate_arguments(schema, {"path": "a.txt", "limit": 3}) == []
    errors = validate_arguments(schema, {"limit": "many", "mode": "delete"})
    assert any("path" in e for e in errors)
    assert any("limit" in e for e in errors)
    assert any("mode" in e for e in errors)


def test_filesystem_restriction(tmp_path):
    server = McpServer(name="fs", user_id="u1", permissions={"filesystem_roots": [str(tmp_path)]})
    _check_filesystem(server, "read_file", {"path": str(tmp_path / "notes.txt")})
    with pytest.raises(AppError) as exc:
        _check_filesystem(server, "read_file", {"path": str(tmp_path.parent / "secret.txt")})
    assert exc.value.status_code == 403


def _server_with_tool(db, user, *, enabled=True, tool_enabled=True, requires_confirmation=True, allowed=None):
    server = McpServer(user_id=user.id, name="test-server", transport="stdio", command="echo",
                       enabled=enabled, permissions={"require_confirmation": True, "allowed_tools": allowed or []})
    db.add(server)
    db.commit()
    db.refresh(server)
    tool = McpTool(server_id=server.id, name="read_file", enabled=tool_enabled, requires_confirmation=requires_confirmation,
                   input_schema={"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]})
    db.add(tool)
    db.commit()
    db.refresh(tool)
    return server, tool


@pytest.fixture()
def mcp_user(db):
    import uuid

    from app.core.security import hash_password

    user = User(email=f"mcp-{uuid.uuid4().hex[:8]}@example.com", password_hash=hash_password("password123"))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def test_execute_requires_confirmation(db, mcp_user):
    server, tool = _server_with_tool(db, mcp_user)
    with pytest.raises(AppError) as exc:
        execute_tool(db, mcp_user, server, "read_file", {"path": "x.txt"}, confirmed=False)
    assert exc.value.status_code == 409


def test_execute_disabled_server(db, mcp_user):
    server, _ = _server_with_tool(db, mcp_user, enabled=False)
    with pytest.raises(AppError) as exc:
        execute_tool(db, mcp_user, server, "read_file", {"path": "x.txt"}, confirmed=True)
    assert exc.value.status_code == 403


def test_execute_disabled_tool(db, mcp_user):
    server, _ = _server_with_tool(db, mcp_user, tool_enabled=False)
    with pytest.raises(AppError) as exc:
        execute_tool(db, mcp_user, server, "read_file", {"path": "x.txt"}, confirmed=True)
    assert exc.value.status_code == 403


def test_execute_tool_not_in_allowlist(db, mcp_user):
    server, _ = _server_with_tool(db, mcp_user, allowed=["write_file"])
    with pytest.raises(AppError) as exc:
        execute_tool(db, mcp_user, server, "read_file", {"path": "x.txt"}, confirmed=True)
    assert exc.value.status_code == 403


def test_execute_invalid_arguments(db, mcp_user):
    server, _ = _server_with_tool(db, mcp_user)
    with pytest.raises(AppError) as exc:
        execute_tool(db, mcp_user, server, "read_file", {}, confirmed=True)
    assert exc.value.status_code == 422


def test_server_encryption_roundtrip(db, mcp_user):
    from app.core.crypto import decrypt_secret, encrypt_secret

    token = encrypt_secret('{"TOKEN": "secret-value"}')
    assert "secret-value" not in token
    assert "secret-value" in decrypt_secret(token)
