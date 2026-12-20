import json

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, owned
from app.core.crypto import decrypt_secret, encrypt_secret
from app.core.ssrf import UnsafeURLError, validate_outbound_url
from app.db.models import McpCallLog, McpServer, McpTool, Project, User
from app.db.session import get_db
from app.schemas.ai import (
    McpResourceOut,
    McpServerCreate,
    McpServerOut,
    McpServerUpdate,
    McpToolCallIn,
    McpToolCallOut,
    McpToolOut,
    McpToolToggle,
)
from app.services.mcp.agent import mcp_agent_turn
from app.services.mcp.manager import (
    McpError,
    discover_and_store,
    execute_tool,
    list_prompts,
    list_resources,
    read_resource,
    test_connection,
)

router = APIRouter(prefix="/mcp", tags=["mcp"])


@router.get("/servers", response_model=list[McpServerOut])
def list_servers(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(McpServer).where(McpServer.user_id == user.id).order_by(McpServer.created_at)).all()


@router.post("/servers", response_model=McpServerOut, status_code=201)
def create_server(data: McpServerCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if data.transport == "http":
        if not data.url:
            raise HTTPException(422, "Streamable HTTP MCP servers need a URL")
        try:
            validate_outbound_url(data.url)
        except UnsafeURLError as exc:
            raise HTTPException(422, f"Unsafe MCP URL: {exc}")
    elif not data.command:
        raise HTTPException(422, "stdio MCP servers need a command")
    server = McpServer(
        user_id=user.id, name=data.name, transport=data.transport, command=data.command,
        args=data.args, url=data.url, enabled=data.enabled,
        env_encrypted=encrypt_secret(json.dumps(data.env)) if data.env else "",
        headers_encrypted=encrypt_secret(json.dumps(data.headers)) if data.headers else "",
        permissions={
            "require_confirmation": True,
            "filesystem_roots": [],
            **(data.permissions or {}),
        },
    )
    db.add(server)
    db.commit()
    db.refresh(server)
    return server


@router.patch("/servers/{server_id}", response_model=McpServerOut)
def update_server(server_id: str, data: McpServerUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    server = owned(db, McpServer, server_id, user)
    payload = data.model_dump(exclude_unset=True)
    if payload.get("url"):
        try:
            validate_outbound_url(payload["url"])
        except UnsafeURLError as exc:
            raise HTTPException(422, f"Unsafe MCP URL: {exc}")
    if "env" in payload:
        env = payload.pop("env")
        if env is not None:
            server.env_encrypted = encrypt_secret(json.dumps(env)) if env else ""
    if "headers" in payload:
        headers = payload.pop("headers")
        if headers is not None:
            server.headers_encrypted = encrypt_secret(json.dumps(headers)) if headers else ""
    for key, value in payload.items():
        setattr(server, key, value)
    db.commit()
    db.refresh(server)
    return server


@router.delete("/servers/{server_id}", status_code=204)
def delete_server(server_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    server = owned(db, McpServer, server_id, user)
    db.query(McpTool).filter(McpTool.server_id == server.id).delete()
    db.delete(server)
    db.commit()
    return Response(status_code=204)


@router.post("/servers/{server_id}/test")
def test_server(server_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    server = owned(db, McpServer, server_id, user)
    result = test_connection(server)
    server.last_status = {**result}
    db.commit()
    return result


@router.post("/servers/{server_id}/discover")
def discover(server_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    server = owned(db, McpServer, server_id, user)
    try:
        return discover_and_store(db, server)
    except McpError as exc:
        raise HTTPException(502, str(exc)[:500])


@router.get("/servers/{server_id}/tools", response_model=list[McpToolOut])
def tools(server_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    server = owned(db, McpServer, server_id, user)
    return db.scalars(select(McpTool).where(McpTool.server_id == server.id).order_by(McpTool.name)).all()


@router.patch("/tools/{tool_id}", response_model=McpToolOut)
def toggle_tool(tool_id: str, data: McpToolToggle, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tool = db.get(McpTool, tool_id)
    if tool is None:
        raise HTTPException(404, "Tool not found")
    server = db.get(McpServer, tool.server_id)
    if server is None or server.user_id != user.id:
        raise HTTPException(404, "Tool not found")
    if data.enabled is not None:
        tool.enabled = data.enabled
    if data.requires_confirmation is not None:
        tool.requires_confirmation = data.requires_confirmation
    db.commit()
    db.refresh(tool)
    return tool


@router.post("/tools/call", response_model=McpToolCallOut)
def call_tool(data: McpToolCallIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    server = owned(db, McpServer, data.server_id, user)
    result = execute_tool(db, user, server, data.tool_name, data.arguments, data.confirmed)
    return McpToolCallOut(ok=result["ok"], result=result["result"][:20000])


@router.get("/servers/{server_id}/resources", response_model=list[McpResourceOut])
def resources(server_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    server = owned(db, McpServer, server_id, user)
    return [McpResourceOut(**r) for r in list_resources(server)]


@router.post("/servers/{server_id}/resources/read")
def read_server_resource(server_id: str, payload: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    server = owned(db, McpServer, server_id, user)
    uri = str(payload.get("uri") or "")
    if not uri:
        raise HTTPException(422, "uri is required")
    try:
        return {"uri": uri, "content": read_resource(server, uri)[:100000]}
    except McpError as exc:
        raise HTTPException(502, str(exc)[:500])


@router.get("/servers/{server_id}/prompts")
def prompts(server_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    server = owned(db, McpServer, server_id, user)
    return list_prompts(server)


@router.get("/logs")
def logs(limit: int = Query(50, le=200), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(McpCallLog).where(McpCallLog.user_id == user.id).order_by(McpCallLog.created_at.desc()).limit(limit)
    ).all()
    return [
        {"id": r.id, "server_id": r.server_id, "tool_name": r.tool_name, "status": r.status,
         "arguments": r.arguments, "result_preview": r.result_preview[:500], "error": r.error,
         "duration_ms": r.duration_ms, "created_at": r.created_at.isoformat()}
        for r in rows
    ]


@router.post("/agent")
def agent(payload: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = None
    if payload.get("project_id"):
        project = owned(db, Project, str(payload["project_id"]), user)
    return mcp_agent_turn(
        db, user, project, str(payload.get("message") or ""),
        confirmed_tool=payload.get("confirmed_tool"),
        confirmed_arguments=payload.get("confirmed_arguments"),
    )
