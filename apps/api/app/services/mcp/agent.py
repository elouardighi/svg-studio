"""AI + MCP interaction.

The model decides whether one MCP tool is needed, using plain JSON output so it
works with any JSON-capable model (no native tool-calling required). Every call
still goes through the permission checks in the MCP manager: confirmation,
allowlists, schema validation and filesystem roots.
"""
from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import McpServer, McpTool, Project, User
from app.services.ai.base import AIProviderError, ChatMessage
from app.services.ai.manager import NoProviderConfigured, chat
from app.services.mcp.manager import execute_tool
from app.services.story.parser import JSONParseError, parse_json

DECISION_SYSTEM = """You are an agent inside SVG Studio. You may call at most one MCP tool to help the user.
Available tools are listed as `<server>:<tool>` with a JSON schema.
Return ONLY JSON: {"tool": "<server>:<tool>" or null, "arguments": {}, "reason": "<why>", "answer": "<direct answer if no tool>"}
Only choose a tool when it is clearly needed. Never invent tools or arguments."""


def _available_tools(db: Session, user: User) -> tuple[dict, list[dict]]:
    servers = db.scalars(select(McpServer).where(McpServer.user_id == user.id, McpServer.enabled.is_(True))).all()
    index: dict = {}
    listing: list[dict] = []
    for server in servers:
        tools = db.scalars(select(McpTool).where(McpTool.server_id == server.id, McpTool.enabled.is_(True))).all()
        allowed = (server.permissions or {}).get("allowed_tools") or []
        for tool in tools:
            if allowed and tool.name not in allowed:
                continue
            key = f"{server.name}:{tool.name}"
            index[key] = (server, tool)
            listing.append({
                "name": key, "description": tool.description[:300],
                "schema": tool.input_schema, "requires_confirmation": tool.requires_confirmation,
            })
    return index, listing


def mcp_agent_turn(
    db: Session,
    user: User,
    project: Project | None,
    message: str,
    confirmed_tool: str | None = None,
    confirmed_arguments: dict | None = None,
) -> dict:
    index, listing = _available_tools(db, user)
    if not listing:
        return {"reply": "No MCP tools are available. Add a server in MCP Center and discover its tools.", "actions": [], "engine": "local"}
    try:
        if confirmed_tool:
            # The user already approved this exact call in the UI.
            if confirmed_tool not in index:
                return {"reply": f"Unknown tool: {confirmed_tool}", "actions": [], "engine": "local"}
            server, _tool = index[confirmed_tool]
            result = execute_tool(db, user, server, confirmed_tool.split(":", 1)[1], confirmed_arguments or {}, confirmed=True)
            return {"reply": result["result"] or "Tool executed.", "actions": [{"type": "tool_call", "tool": confirmed_tool, "status": "executed"}], "engine": "mcp"}

        context = f"Project: {project.title if project else 'none'}\nAvailable tools:\n{json.dumps(listing, ensure_ascii=False)[:8000]}"
        msgs = [
            ChatMessage("system", DECISION_SYSTEM),
            ChatMessage("user", f"{context}\n\nUser request: {message}"),
        ]
        decision_result = chat(db, user.id, "chat", msgs, json_mode=True, project_id=project.id if project else None)
        decision = parse_json(decision_result.text)
        tool_key = decision.get("tool")
        if not tool_key:
            return {"reply": decision.get("answer") or "I don't need a tool for that.", "actions": [], "engine": "ai"}
        if tool_key not in index:
            return {"reply": f"The model asked for an unknown tool ({tool_key}). No action taken.", "actions": [], "engine": "ai"}
        server, tool = index[tool_key]
        arguments = decision.get("arguments") or {}
        if not isinstance(arguments, dict):
            arguments = {}
        if tool.requires_confirmation or (server.permissions or {}).get("require_confirmation"):
            return {
                "reply": decision.get("reason") or f"Approval needed to run {tool_key}.",
                "actions": [{"type": "tool_call", "tool": tool_key, "arguments": arguments, "status": "pending_confirmation"}],
                "engine": "ai",
            }
        result = execute_tool(db, user, server, tool.name, arguments, confirmed=False)
        followup = [
            ChatMessage("system", "Summarize the tool result for the user in 1-3 sentences. Do not invent anything."),
            ChatMessage("user", f"User asked: {message}\nTool {tool_key} returned:\n{result['result'][:6000]}"),
        ]
        try:
            final = chat(db, user.id, "chat", followup, project_id=project.id if project else None)
            reply = final.text.strip()
        except (AIProviderError, NoProviderConfigured):
            reply = result["result"][:2000]
        return {"reply": reply, "actions": [{"type": "tool_call", "tool": tool_key, "status": "executed"}], "engine": "ai"}
    except NoProviderConfigured:
        return {"reply": "Configure an AI provider to let the assistant choose MCP tools.", "actions": [], "engine": "local"}
    except (AIProviderError, JSONParseError) as exc:
        return {"reply": f"The assistant could not complete the MCP step: {str(exc)[:300]}", "actions": [], "engine": "local"}
