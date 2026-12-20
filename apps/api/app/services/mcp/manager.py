"""MCP client manager: stdio + streamable HTTP, discovery, permissions, logs.

Connections are short-lived per operation (a fresh session per call), which keeps
state out of the process and works with any MCP server implementation. All calls
run in worker threads through sync endpoints, never on the event loop.
"""
from __future__ import annotations

import asyncio
import json
import os
import time
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.crypto import decrypt_secret
from app.core.errors import AppError, forbidden
from app.db.models import McpCallLog, McpServer, McpTool, User
from app.db.base import utcnow

try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    try:  # newer MCP SDK naming
        from mcp.client.streamable_http import streamable_http_client as _streamable_http
        _HTTP_API = "new"
    except ImportError:  # older SDK
        from mcp.client.streamable_http import streamablehttp_client as _streamable_http
        _HTTP_API = "old"
    MCP_AVAILABLE = True
except ImportError:  # pragma: no cover
    MCP_AVAILABLE = False
    _streamable_http = None
    _HTTP_API = "old"


class McpError(Exception):
    pass


def _require_sdk() -> None:
    if not MCP_AVAILABLE:
        raise McpError("The MCP SDK is not installed (pip install mcp)")


def _approved_roots(server: McpServer) -> list[Path]:
    roots = [settings.mcp_roots_path]
    for extra in (server.permissions or {}).get("filesystem_roots", []) or []:
        roots.append(Path(extra))
    resolved: list[Path] = []
    for root in roots:
        try:
            p = root.resolve() if root.is_absolute() else (Path.cwd() / root).resolve()
            p.mkdir(parents=True, exist_ok=True)
            resolved.append(p)
        except OSError:
            continue
    return resolved


def _env_for(server: McpServer) -> dict[str, str]:
    base = {k: v for k, v in os.environ.items() if k in ("PATH", "SYSTEMROOT", "HOME", "USERPROFILE", "TEMP", "TMP", "LANG")}
    if server.env_encrypted:
        try:
            base.update(json.loads(decrypt_secret(server.env_encrypted)))
        except ValueError:
            pass
    return base


def _headers_for(server: McpServer) -> dict[str, str]:
    if not server.headers_encrypted:
        return {}
    try:
        return json.loads(decrypt_secret(server.headers_encrypted))
    except ValueError:
        return {}


async def _with_session(server: McpServer, fn):
    _require_sdk()
    if server.transport == "http":
        if not server.url:
            raise McpError("This MCP server has no URL")
        headers = _headers_for(server)
        if _HTTP_API == "new":
            http_client = None
            try:
                import httpx2

                http_client = httpx2.AsyncClient(headers=headers, timeout=30.0, follow_redirects=True)
            except ImportError:  # pragma: no cover
                pass
            try:
                async with _streamable_http(server.url, http_client=http_client) as streams:
                    read, write = streams[0], streams[1]
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        return await fn(session)
            finally:
                if http_client is not None:
                    await http_client.aclose()
        async with _streamable_http(server.url, headers=headers, timeout=30) as streams:  # type: ignore[call-arg]
            read, write = streams[0], streams[1]
            async with ClientSession(read, write) as session:
                await session.initialize()
                return await fn(session)
    if not server.command:
        raise McpError("This MCP server has no command")
    roots = _approved_roots(server)
    params = StdioServerParameters(
        command=server.command,
        args=server.args or [],
        env=_env_for(server),
        cwd=str(roots[0]) if roots else None,
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            return await fn(session)


def _flatten_exception(exc: BaseException, depth: int = 0) -> str:
    if depth > 4:
        return str(exc)
    subs = getattr(exc, "exceptions", None)
    if subs:
        return " | ".join(_flatten_exception(s, depth + 1) for s in subs)
    return f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__


def _run(coro) -> Any:
    try:
        return asyncio.run(coro)
    except McpError:
        raise
    except BaseException as exc:  # noqa: BLE001 - SDK raises exception groups
        if isinstance(exc, (KeyboardInterrupt, SystemExit)):
            raise
        raise McpError(f"MCP connection failed: {_flatten_exception(exc)}") from exc


# --- discovery -------------------------------------------------------------

def list_tools(server: McpServer) -> list[dict]:
    async def fn(session):
        result = await session.list_tools()
        tools = []
        for t in result.tools:
            schema = getattr(t, "inputSchema", None) or getattr(t, "input_schema", None) or {}
            tools.append({"name": t.name, "description": t.description or "", "input_schema": schema})
        return tools

    return _run(_with_session(server, fn))


def list_resources(server: McpServer) -> list[dict]:
    async def fn(session):
        result = await session.list_resources()
        return [
            {"uri": str(r.uri), "name": r.name, "description": r.description or "",
             "mime_type": getattr(r, "mimeType", None) or getattr(r, "mime_type", None) or ""}
            for r in result.resources
        ]

    try:
        return _run(_with_session(server, fn))
    except McpError:
        return []


def list_prompts(server: McpServer) -> list[dict]:
    async def fn(session):
        result = await session.list_prompts()
        return [
            {"name": p.name, "description": p.description or "", "arguments": [a.model_dump() for a in (p.arguments or [])]}
            for p in result.prompts
        ]

    try:
        return _run(_with_session(server, fn))
    except McpError:
        return []


def read_resource(server: McpServer, uri: str) -> str:
    async def fn(session):
        result = await session.read_resource(uri)
        parts = []
        for item in result.contents:
            if getattr(item, "text", None) is not None:
                parts.append(item.text)
            else:
                parts.append(f"[binary resource {getattr(item, 'mimeType', '')}, {len(getattr(item, 'blob', b'') or b'')} bytes]")
        return "\n".join(parts)

    return _run(_with_session(server, fn))


def discover_and_store(db: Session, server: McpServer) -> dict:
    started = time.monotonic()
    tools = list_tools(server)
    resources = list_resources(server)
    prompts = list_prompts(server)
    existing = {t.name: t for t in db.scalars(select(McpTool).where(McpTool.server_id == server.id)).all()}
    for tool in tools:
        row = existing.get(tool["name"])
        if row is None:
            row = McpTool(server_id=server.id, name=tool["name"], input_schema=tool["input_schema"], enabled=True,
                          requires_confirmation=_looks_dangerous(tool["name"], tool["input_schema"]))
            db.add(row)
        row.description = tool["description"][:2000]
        row.input_schema = tool["input_schema"]
        row.discovered_at = utcnow()
    server.last_status = {
        "ok": True,
        "tools": len(tools),
        "resources": len(resources),
        "prompts": len(prompts),
        "latency_ms": int((time.monotonic() - started) * 1000),
        "checked_at": utcnow().isoformat(),
    }
    db.commit()
    return {**server.last_status, "prompts": prompts}


def test_connection(server: McpServer) -> dict:
    started = time.monotonic()
    try:
        tools = list_tools(server)
        return {"ok": True, "tools": len(tools), "latency_ms": int((time.monotonic() - started) * 1000), "detail": f"Connected, {len(tools)} tool(s)."}
    except McpError as exc:
        return {"ok": False, "latency_ms": int((time.monotonic() - started) * 1000), "detail": str(exc)[:400]}


# --- permissions -----------------------------------------------------------

DANGEROUS_HINTS = ("write", "delete", "remove", "move", "rename", "execute", "run", "shell", "command", "create", "update", "insert", "drop", "push", "commit", "send", "post")
PATH_KEYS = ("path", "file", "filename", "directory", "dir", "folder", "root", "source", "destination", "target")


def _looks_dangerous(name: str, schema: dict) -> bool:
    low = name.lower()
    return any(hint in low for hint in DANGEROUS_HINTS)


def validate_arguments(schema: dict, arguments: dict) -> list[str]:
    errors: list[str] = []
    props = (schema or {}).get("properties", {}) or {}
    required = (schema or {}).get("required", []) or []
    for key in required:
        if key not in arguments:
            errors.append(f"Missing required argument: {key}")
    type_map = {"string": str, "number": (int, float), "integer": int, "boolean": bool, "array": list, "object": dict}
    for key, value in arguments.items():
        if key in props:
            expected = props[key].get("type")
            py = type_map.get(expected)
            if py and not isinstance(value, py):
                errors.append(f"Argument '{key}' should be {expected}")
            if expected == "string" and props[key].get("enum") and value not in props[key]["enum"]:
                errors.append(f"Argument '{key}' must be one of {props[key]['enum']}")
    return errors


def _check_filesystem(server: McpServer, tool_name: str, arguments: dict) -> None:
    roots = _approved_roots(server)
    for key, value in arguments.items():
        if not isinstance(value, str) or not value:
            continue
        looks_like_path = (
            key.lower() in PATH_KEYS
            or any(sep in value for sep in ("/", "\\"))
            or value.lower().endswith((".txt", ".md", ".json", ".csv", ".svg", ".pdf", ".png", ".jpg"))
        )
        if not looks_like_path:
            continue
        try:
            candidate = Path(value)
            candidate = candidate.resolve() if candidate.is_absolute() else (roots[0] / candidate).resolve()
        except (OSError, ValueError):
            continue
        if not any(str(candidate).lower().startswith(str(root).lower()) for root in roots):
            raise forbidden(
                f"Filesystem access outside approved directories is blocked ({value}). "
                "Add the directory to this server's approved roots first."
            )


def tool_row(db: Session, server_id: str, tool_name: str) -> McpTool | None:
    return db.scalar(select(McpTool).where(McpTool.server_id == server_id, McpTool.name == tool_name))


def execute_tool(db: Session, user: User, server: McpServer, tool_name: str, arguments: dict, confirmed: bool = False) -> dict:
    if server.user_id != user.id:
        raise AppError(404, "MCP server not found", "not_found")
    if not server.enabled:
        raise forbidden("This MCP server is disabled")
    row = tool_row(db, server.id, tool_name)
    if row is None:
        raise AppError(404, f"Tool '{tool_name}' is not discovered on this server", "not_found")
    if not row.enabled:
        raise forbidden(f"Tool '{tool_name}' is disabled")
    perms = server.permissions or {}
    allowed = perms.get("allowed_tools") or []
    if allowed and tool_name not in allowed:
        raise forbidden(f"Tool '{tool_name}' is not in the allowed list for this server")
    if (row.requires_confirmation or perms.get("require_confirmation")) and not confirmed:
        raise AppError(409, f"Tool '{tool_name}' requires explicit confirmation", "confirmation_required")
    errors = validate_arguments(row.input_schema or {}, arguments or {})
    if errors:
        raise AppError(422, "; ".join(errors), "invalid_arguments")
    _check_filesystem(server, tool_name, arguments or {})

    started = time.monotonic()

    async def fn(session):
        return await asyncio.wait_for(session.call_tool(tool_name, arguments or {}), timeout=120)

    try:
        result = _run(_with_session(server, fn))
    except McpError as exc:
        db.add(McpCallLog(user_id=user.id, server_id=server.id, tool_name=tool_name, arguments=arguments or {},
                          status="error", error=str(exc)[:2000], duration_ms=int((time.monotonic() - started) * 1000),
                          created_at=utcnow()))
        db.commit()
        raise AppError(502, f"MCP tool failed: {exc}", "mcp_error")
    parts: list[str] = []
    for item in getattr(result, "content", None) or []:
        text = getattr(item, "text", None)
        if text is not None:
            parts.append(text)
        else:
            parts.append(f"[{getattr(item, 'type', 'content')} content]")
    output = "\n".join(parts)
    db.add(McpCallLog(user_id=user.id, server_id=server.id, tool_name=tool_name, arguments=arguments or {},
                      status="error" if getattr(result, "isError", False) else "ok",
                      result_preview=output[:4000], duration_ms=int((time.monotonic() - started) * 1000),
                      created_at=utcnow()))
    db.commit()
    return {"ok": not getattr(result, "isError", False), "result": output}
