"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bot,
  ChevronDown,
  ChevronRight,
  FileText,
  Folder,
  Plug,
  Plus,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Trash2,
  Wrench,
} from "lucide-react";
import { useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { McpServer, McpTool, Project } from "@/lib/types";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ConfirmDialog, Dialog } from "@/components/ui/dialog";
import { EmptyState, PageHeader } from "@/components/ui/feedback";
import { Field, Input, Select, Textarea } from "@/components/ui/input";
import { Switch } from "@/components/ui/controls";
import { timeAgo } from "@/lib/utils";
import { toast } from "@/stores/toast";

interface ResourceInfo { uri: string; name: string; description: string; mime_type: string }
interface McpLog { id: string; tool_name: string; status: string; duration_ms: number; result_preview: string; error: string; created_at: string }

export default function McpPage() {
  return (
    <AppShell>
      <McpCenter />
    </AppShell>
  );
}

function McpCenter() {
  const qc = useQueryClient();
  const servers = useQuery({ queryKey: ["mcp-servers"], queryFn: () => api.get<McpServer[]>("/mcp/servers") });
  const logs = useQuery({ queryKey: ["mcp-logs"], queryFn: () => api.get<McpLog[]>("/mcp/logs?limit=30") });
  const [addOpen, setAddOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<McpServer | null>(null);

  async function remove() {
    if (!deleteTarget) return;
    try {
      await api.del(`/mcp/servers/${deleteTarget.id}`);
      qc.invalidateQueries({ queryKey: ["mcp-servers"] });
      toast.success("MCP server removed");
    } catch (err) {
      toast.error("Could not remove", err instanceof ApiError ? err.message : String(err));
    }
  }

  return (
    <>
      <PageHeader
        title="MCP center"
        description="Model Context Protocol servers give the assistant real tools - files, databases, browsers, your own services - under explicit permissions."
        actions={<Button onClick={() => setAddOpen(true)}><Plus size={15} /> Add MCP server</Button>}
      />
      <div className="grid gap-5 xl:grid-cols-[1.55fr_1fr]">
        <div className="space-y-3">
          {servers.isLoading && <Card className="h-32 animate-pulse" />}
          {!servers.isLoading && (servers.data || []).length === 0 && (
            <EmptyState icon={<Plug size={18} />} title="No MCP servers" description="Connect a filesystem server, GitHub, a database, browser automation or a custom business server." action={<Button size="sm" onClick={() => setAddOpen(true)}><Plus size={13} /> Add a server</Button>} />
          )}
          {(servers.data || []).map((server) => (
            <ServerCard key={server.id} server={server} onDelete={() => setDeleteTarget(server)} />
          ))}
        </div>
        <div className="space-y-4">
          <AgentPlayground />
          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><FileText size={14} className="text-accent-2" /> Execution log</CardTitle></CardHeader>
            <CardContent className="max-h-64 space-y-1.5 overflow-y-auto">
              {(logs.data || []).length === 0 && <p className="text-[12px] text-muted">No tool executions yet.</p>}
              {(logs.data || []).map((log) => (
                <div key={log.id} className="rounded-lg border border-edge/70 p-2 text-[11px]">
                  <div className="flex items-center gap-2">
                    <span className={"h-1.5 w-1.5 rounded-full " + (log.status === "ok" ? "bg-success" : "bg-danger")} />
                    <span className="font-mono">{log.tool_name}</span>
                    <span className="ml-auto text-muted">{log.duration_ms}ms · {timeAgo(log.created_at)}</span>
                  </div>
                  {(log.result_preview || log.error) && <div className="mt-1 line-clamp-2 text-[10px] text-muted">{log.error || log.result_preview}</div>}
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>

      <AddServerDialog open={addOpen} onClose={() => setAddOpen(false)} />
      <ConfirmDialog open={!!deleteTarget} onClose={() => setDeleteTarget(null)} onConfirm={remove} title={`Remove ${deleteTarget?.name}?`} description="Its tools and permissions are deleted. The server process itself is untouched." confirmLabel="Remove server" destructive />
    </>
  );
}

function ServerCard({ server, onDelete }: { server: McpServer; onDelete: () => void }) {
  const qc = useQueryClient();
  const [expanded, setExpanded] = useState(false);
  const [busy, setBusy] = useState("");
  const [resourceList, setResourceList] = useState<ResourceInfo[] | null>(null);
  const [reading, setReading] = useState<string | null>(null);
  const [resourceContent, setResourceContent] = useState("");
  const tools = useQuery({ queryKey: ["mcp-tools", server.id], queryFn: () => api.get<McpTool[]>(`/mcp/servers/${server.id}/tools`), enabled: expanded });
  const status = server.last_status as { ok?: boolean; tools?: number; latency_ms?: number; checked_at?: string } | undefined;

  async function test() {
    setBusy("test");
    try {
      const result = await api.post<{ ok: boolean; detail: string; latency_ms: number }>(`/mcp/servers/${server.id}/test`);
      qc.invalidateQueries({ queryKey: ["mcp-servers"] });
      if (result.ok) toast.success("MCP server connected", `${result.latency_ms}ms · ${result.detail}`);
      else toast.error("Connection failed", result.detail);
    } catch (err) {
      toast.error("Test failed", err instanceof ApiError ? err.message : String(err));
    } finally {
      setBusy("");
    }
  }

  async function discover() {
    setBusy("discover");
    try {
      const result = await api.post<{ tools: number; resources: number; prompts: number }>(`/mcp/servers/${server.id}/discover`);
      qc.invalidateQueries({ queryKey: ["mcp-servers"] });
      qc.invalidateQueries({ queryKey: ["mcp-tools", server.id] });
      toast.success("Discovery complete", `${result.tools} tools · ${result.resources} resources · ${result.prompts} prompts`);
      setExpanded(true);
    } catch (err) {
      toast.error("Discovery failed", err instanceof ApiError ? err.message : String(err));
    } finally {
      setBusy("");
    }
  }

  async function toggleServer(enabled: boolean) {
    try {
      await api.patch(`/mcp/servers/${server.id}`, { enabled });
      qc.invalidateQueries({ queryKey: ["mcp-servers"] });
    } catch {
      toast.error("Could not update the server");
    }
  }

  async function togglePermission(key: string, value: unknown) {
    try {
      await api.patch(`/mcp/servers/${server.id}`, { permissions: { ...(server.permissions || {}), [key]: value } });
      qc.invalidateQueries({ queryKey: ["mcp-servers"] });
    } catch {
      toast.error("Could not update permissions");
    }
  }

  async function toggleTool(tool: McpTool, patch: { enabled?: boolean; requires_confirmation?: boolean }) {
    try {
      await api.patch(`/mcp/tools/${tool.id}`, patch);
      qc.invalidateQueries({ queryKey: ["mcp-tools", server.id] });
    } catch {
      toast.error("Could not update the tool");
    }
  }

  async function loadResources() {
    try {
      setResourceList(await api.get<ResourceInfo[]>(`/mcp/servers/${server.id}/resources`));
    } catch (err) {
      toast.error("Could not list resources", err instanceof ApiError ? err.message : String(err));
      setResourceList([]);
    }
  }

  async function readResource(uri: string) {
    setReading(uri);
    try {
      const res = await api.post<{ content: string }>(`/mcp/servers/${server.id}/resources/read`, { uri });
      setResourceContent(res.content);
    } catch (err) {
      toast.error("Could not read resource", err instanceof ApiError ? err.message : String(err));
    } finally {
      setReading(null);
    }
  }

  const perms = server.permissions || {};

  return (
    <Card>
      <CardContent className="space-y-2.5 p-4">
        <div className="flex items-start justify-between gap-2">
          <button className="flex min-w-0 items-center gap-2 text-left" onClick={() => setExpanded((v) => !v)}>
            {expanded ? <ChevronDown size={13} className="shrink-0 text-muted" /> : <ChevronRight size={13} className="shrink-0 text-muted" />}
            <div className="min-w-0">
              <div className="flex items-center gap-1.5">
                <h3 className="truncate text-[13px] font-semibold">{server.name}</h3>
                <Badge variant="muted">{server.transport}</Badge>
                {status?.checked_at ? <Badge variant={status.ok ? "success" : "danger"}>{status.ok ? `${status.tools ?? 0} tools` : "unreachable"}</Badge> : <Badge variant="muted">not tested</Badge>}
              </div>
              <div className="mt-0.5 truncate font-mono text-[10px] text-muted">{server.transport === "http" ? server.url : `${server.command} ${server.args.join(" ")}`}</div>
            </div>
          </button>
          <Switch checked={server.enabled} onChange={toggleServer} />
        </div>

        <div className="flex items-center gap-1.5">
          <Button size="sm" variant="secondary" onClick={test} disabled={!!busy}><RefreshCw size={11} className={busy === "test" ? "animate-spin" : ""} /> Test</Button>
          <Button size="sm" variant="secondary" onClick={discover} disabled={!!busy}><Sparkles size={11} /> Discover</Button>
          <Button size="sm" variant="ghost" onClick={loadResources}><Folder size={11} /> Resources</Button>
          <Button size="sm" variant="ghost" className="ml-auto text-danger/70 hover:text-danger" onClick={onDelete}><Trash2 size={11} /></Button>
        </div>

        {expanded && (
          <div className="space-y-3 border-t border-edge pt-3">
            <div className="flex flex-wrap items-center gap-3 text-[11px]">
              <label className="flex items-center gap-1.5">
                <Switch checked={!!perms.require_confirmation} onChange={(v) => togglePermission("require_confirmation", v)} />
                Require confirmation for every tool
              </label>
              <span className="flex items-center gap-1 text-muted"><ShieldAlert size={10} /> Approved filesystem roots: {(perms.filesystem_roots as string[] | undefined)?.join(", ") || "storage/mcp"}</span>
            </div>

            <div className="space-y-1">
              {(tools.data || []).length === 0 && <p className="text-[11px] text-muted">No tools discovered yet. Click Discover.</p>}
              {(tools.data || []).map((tool) => (
                <div key={tool.id} className="rounded-lg border border-edge/70 p-2">
                  <div className="flex items-center gap-2">
                    <Wrench size={10} className="shrink-0 text-muted" />
                    <span className="truncate font-mono text-[11px]">{tool.name}</span>
                    <div className="ml-auto flex items-center gap-2 text-[10px] text-muted">
                      <label className="flex items-center gap-1"><Switch checked={tool.enabled} onChange={(v) => toggleTool(tool, { enabled: v })} /> enabled</label>
                      <label className="flex items-center gap-1"><Switch checked={tool.requires_confirmation} onChange={(v) => toggleTool(tool, { requires_confirmation: v })} /> confirm</label>
                    </div>
                  </div>
                  {tool.description && <p className="mt-1 line-clamp-2 text-[10.5px] leading-relaxed text-muted">{tool.description}</p>}
                </div>
              ))}
            </div>
          </div>
        )}
      </CardContent>

      <Dialog open={resourceList !== null} onClose={() => { setResourceList(null); setResourceContent(""); }} title="MCP resources" description="Read-only context exposed by the server." size="lg">
        {resourceContent ? (
          <div>
            <Button variant="secondary" size="sm" onClick={() => setResourceContent("")}>Back to the list</Button>
            <pre className="mt-3 max-h-[50vh] overflow-auto whitespace-pre-wrap rounded-lg border border-edge bg-black/30 p-3 text-[11px]">{resourceContent}</pre>
          </div>
        ) : (
          <div className="space-y-1.5">
            {(resourceList || []).length === 0 && <p className="text-[12px] text-muted">This server exposes no resources (or is unreachable).</p>}
            {(resourceList || []).map((r) => (
              <button key={r.uri} onClick={() => readResource(r.uri)} className="flex w-full items-center gap-2 rounded-lg border border-edge p-2 text-left transition hover:border-accent/30">
                <FileText size={12} className="shrink-0 text-muted" />
                <div className="min-w-0 flex-1">
                  <div className="truncate text-[11.5px]">{r.name}</div>
                  <div className="truncate font-mono text-[9.5px] text-muted">{r.uri}</div>
                </div>
                {reading === r.uri && <RefreshCw size={11} className="animate-spin" />}
              </button>
            ))}
          </div>
        )}
      </Dialog>
    </Card>
  );
}

function AgentPlayground() {
  const projects = useQuery({ queryKey: ["projects"], queryFn: () => api.get<Project[]>("/projects") });
  const [message, setMessage] = useState("");
  const [projectId, setProjectId] = useState("");
  const [turns, setTurns] = useState<{ role: "user" | "assistant"; text: string; action?: { tool: string; arguments: Record<string, unknown>; status: string } }[]>([]);
  const [busy, setBusy] = useState(false);

  async function send(confirmAction?: { tool: string; arguments: Record<string, unknown> }) {
    if (!message.trim() && !confirmAction) return;
    const text = confirmAction ? `Run ${confirmAction.tool}` : message;
    setTurns((t) => [...t, { role: "user", text }, ...(confirmAction ? [] : [])]);
    setBusy(true);
    try {
      const res = await api.post<{ reply: string; engine: string; actions: { type: string; tool?: string; arguments?: Record<string, unknown>; status?: string }[] }>("/mcp/agent", {
        message: confirmAction ? `Run the tool ${confirmAction.tool}` : message,
        project_id: projectId || null,
        confirmed_tool: confirmAction?.tool || null,
        confirmed_arguments: confirmAction?.arguments || null,
      });
      const pending = res.actions.find((a) => a.status === "pending_confirmation");
      setTurns((t) => [...t, {
        role: "assistant", text: res.reply,
        action: pending ? { tool: pending.tool || "", arguments: pending.arguments || {}, status: "pending" } : undefined,
      }]);
      setMessage("");
    } catch (err) {
      toast.error("Agent failed", err instanceof ApiError ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><Bot size={14} className="text-accent" /> MCP agent</CardTitle>
        <p className="text-[11.5px] leading-relaxed text-muted">The model may choose one tool. Anything marked for confirmation waits for your click.</p>
      </CardHeader>
      <CardContent className="space-y-2.5">
        <div className="max-h-56 space-y-2 overflow-y-auto">
          {turns.length === 0 && <p className="text-[11.5px] text-muted">Ask something that needs a tool, e.g. “List my project files” or “Check my last render log”.</p>}
          {turns.map((turn, i) => (
            <div key={i} className={"rounded-lg p-2 text-[11.5px] leading-relaxed " + (turn.role === "user" ? "ml-6 bg-accent/[0.08] text-ink" : "mr-4 border border-edge bg-white/[0.02]")}>
              {turn.text}
              {turn.action?.status === "pending" && (
                <div className="mt-2 rounded-md border border-warning/25 bg-warning/[0.06] p-2 text-[10.5px]">
                  <div className="mb-1 flex items-center gap-1 text-warning"><ShieldAlert size={10} /> Approval required: <span className="font-mono">{turn.action.tool}</span></div>
                  <pre className="mb-1.5 overflow-x-auto text-[9.5px] text-muted">{JSON.stringify(turn.action.arguments, null, 2)}</pre>
                  <Button size="sm" variant="secondary" onClick={() => send({ tool: turn.action!.tool, arguments: turn.action!.arguments })} disabled={busy}>Approve & run</Button>
                </div>
              )}
            </div>
          ))}
        </div>
        <Select value={projectId} onChange={(e) => setProjectId(e.target.value)} className="h-8 text-[11.5px]">
          <option value="">No project context</option>
          {(projects.data || []).map((p) => <option key={p.id} value={p.id}>{p.title}</option>)}
        </Select>
        <div className="flex gap-1.5">
          <Input value={message} onChange={(e) => setMessage(e.target.value)} onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && send()} placeholder="Ask the agent…" className="h-8 text-[12px]" />
          <Button size="sm" onClick={() => send()} disabled={busy || !message.trim()}>{busy ? <RefreshCw size={12} className="animate-spin" /> : <Sparkles size={12} />}</Button>
        </div>
      </CardContent>
    </Card>
  );
}

function AddServerDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [transport, setTransport] = useState("stdio");
  const [command, setCommand] = useState("npx");
  const [args, setArgs] = useState("-y @modelcontextprotocol/server-filesystem ./storage/mcp");
  const [url, setUrl] = useState("");
  const [env, setEnv] = useState("{}");
  const [headers, setHeaders] = useState("{}");
  const [roots, setRoots] = useState("");
  const [confirmAll, setConfirmAll] = useState(true);
  const [saving, setSaving] = useState(false);

  async function save() {
    let parsedEnv: Record<string, string> = {};
    let parsedHeaders: Record<string, string> = {};
    try {
      parsedEnv = JSON.parse(env || "{}");
      parsedHeaders = JSON.parse(headers || "{}");
    } catch {
      toast.error("Env and headers must be valid JSON");
      return;
    }
    setSaving(true);
    try {
      await api.post("/mcp/servers", {
        name,
        transport,
        command: transport === "stdio" ? command : "",
        args: transport === "stdio" ? args.split(/\s+/).filter(Boolean) : [],
        url: transport === "http" ? url : "",
        env: parsedEnv,
        headers: parsedHeaders,
        permissions: {
          require_confirmation: confirmAll,
          filesystem_roots: roots.split(",").map((r) => r.trim()).filter(Boolean),
          allowed_tools: [],
        },
      });
      qc.invalidateQueries({ queryKey: ["mcp-servers"] });
      toast.success("MCP server added", "Test the connection, then discover its tools.");
      onClose();
    } catch (err) {
      toast.error("Could not add the server", err instanceof ApiError ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog open={open} onClose={onClose} title="Add MCP server" description="stdio servers run a local command; HTTP servers connect to a streamable endpoint." size="lg">
      <div className="space-y-3.5">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Name"><Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Filesystem" /></Field>
          <Field label="Transport">
            <Select value={transport} onChange={(e) => setTransport(e.target.value)}>
              <option value="stdio">stdio (local command)</option>
              <option value="http">Streamable HTTP</option>
            </Select>
          </Field>
        </div>
        {transport === "stdio" ? (
          <>
            <Field label="Command"><Input value={command} onChange={(e) => setCommand(e.target.value)} placeholder="npx" /></Field>
            <Field label="Arguments" hint="Space separated. Example: -y @modelcontextprotocol/server-filesystem ./storage/mcp">
              <Input value={args} onChange={(e) => setArgs(e.target.value)} />
            </Field>
            <Field label="Environment variables (JSON, encrypted)">
              <Textarea rows={2} value={env} onChange={(e) => setEnv(e.target.value)} className="font-mono text-[11px]" placeholder='{"GITHUB_TOKEN": "ghp_…"}' />
            </Field>
          </>
        ) : (
          <>
            <Field label="Server URL"><Input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="http://localhost:3001/mcp" /></Field>
            <Field label="Headers (JSON, encrypted)">
              <Textarea rows={2} value={headers} onChange={(e) => setHeaders(e.target.value)} className="font-mono text-[11px]" placeholder='{"Authorization": "Bearer …"}' />
            </Field>
          </>
        )}
        <Field label="Extra approved filesystem roots (comma separated)" hint="Tool path arguments outside these roots and the default storage/mcp are rejected.">
          <Input value={roots} onChange={(e) => setRoots(e.target.value)} placeholder="C:\Users\me\Documents\approved" />
        </Field>
        <div className="flex items-center justify-between rounded-xl border border-edge p-3">
          <div>
            <div className="text-[12px] font-medium">Require confirmation for every tool</div>
            <div className="text-[10.5px] text-muted">Recommended. Individual tools can be relaxed later.</div>
          </div>
          <Switch checked={confirmAll} onChange={setConfirmAll} />
        </div>
        <div className="rounded-lg border border-warning/20 bg-warning/[0.04] p-2.5 text-[10.5px] leading-relaxed text-warning/90">
          stdio servers execute the command you enter on this machine. Only add servers you trust.
        </div>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button onClick={save} disabled={!name.trim() || saving || (transport === "stdio" ? !command.trim() : !url.trim())}>{saving ? "Adding…" : "Add server"}</Button>
        </div>
      </div>
    </Dialog>
  );
}
