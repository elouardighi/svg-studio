"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  Check,
  Cloud,
  Cpu,
  PlugZap,
  Plus,
  RefreshCw,
  Route,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { Generation, ModelConfig, Provider, ProviderPreset, TaskRoute, UsageStat } from "@/lib/types";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ConfirmDialog, Dialog } from "@/components/ui/dialog";
import { EmptyState, PageHeader, Skeleton } from "@/components/ui/feedback";
import { Field, Input, Select, Textarea } from "@/components/ui/input";
import { Switch } from "@/components/ui/controls";
import { timeAgo, titleCase } from "@/lib/utils";
import { toast } from "@/stores/toast";

interface TaskInfo { key: string; label: string }
interface ProviderTest { ok: boolean; latency_ms: number; detail: string; models_found?: number }

export default function ProvidersPage() {
  return (
    <AppShell>
      <Providers />
    </AppShell>
  );
}

function Providers() {
  const qc = useQueryClient();
  const providers = useQuery({ queryKey: ["providers"], queryFn: () => api.get<Provider[]>("/providers") });
  const tasks = useQuery({ queryKey: ["tasks"], queryFn: () => api.get<TaskInfo[]>("/tasks") });
  const routes = useQuery({ queryKey: ["routes"], queryFn: () => api.get<TaskRoute[]>("/routes") });
  const usage = useQuery({ queryKey: ["usage"], queryFn: () => api.get<UsageStat[]>("/usage") });
  const generations = useQuery({ queryKey: ["generations"], queryFn: () => api.get<Generation[]>("/generations?limit=12") });

  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<Provider | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Provider | null>(null);

  const remove = useMutation({
    mutationFn: (id: string) => api.del(`/providers/${id}`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["providers"] });
      qc.invalidateQueries({ queryKey: ["routes"] });
      toast.success("Provider removed");
    },
    onError: (err) => toast.error("Could not remove", err instanceof ApiError ? err.message : String(err)),
  });

  const usageTotals = useMemo(() => {
    const rows = usage.data || [];
    return {
      requests: rows.reduce((s, r) => s + r.requests, 0),
      tokens: rows.reduce((s, r) => s + r.prompt_tokens + r.completion_tokens, 0),
      cost: rows.reduce((s, r) => s + r.cost_estimate, 0),
    };
  }, [usage.data]);

  const providerList = providers.data || [];

  return (
    <>
      <PageHeader
        title="AI providers"
        description="Any OpenAI-compatible endpoint, Anthropic, Gemini, or local servers - routed per task."
        actions={<Button onClick={() => { setEditing(null); setDialogOpen(true); }}><Plus size={15} /> Add provider</Button>}
      />

      {providers.isLoading ? (
        <div className="grid gap-3 md:grid-cols-2">{[0, 1].map((i) => <Skeleton key={i} className="h-40" />)}</div>
      ) : providerList.length === 0 ? (
        <EmptyState icon={<PlugZap size={18} />} title="No AI provider configured" description="Without one, the built-in template engine structures stories. Add a cloud provider or point at a local server (Ollama, LM Studio, llama.cpp)." action={<Button size="sm" onClick={() => setDialogOpen(true)}><Plus size={13} /> Add your first provider</Button>} />
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {providerList.map((p) => (
            <ProviderCard key={p.id} provider={p} onEdit={() => { setEditing(p); setDialogOpen(true); }} onDelete={() => setDeleteTarget(p)} />
          ))}
        </div>
      )}

      <div className="mt-6 grid gap-5 xl:grid-cols-[1.6fr_1fr]">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><Route size={14} className="text-accent" /> Task routing</CardTitle>
            <p className="text-[11.5px] leading-relaxed text-muted">Assign a different model to each job. Unrouted tasks use the first enabled provider.</p>
          </CardHeader>
          <CardContent className="space-y-2">
            {(tasks.data || []).map((task) => {
              const route = (routes.data || []).find((r) => r.task === task.key);
              return <RouteRow key={task.key} task={task} route={route} providers={providerList} />;
            })}
          </CardContent>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><Activity size={14} className="text-accent-2" /> Usage</CardTitle></CardHeader>
            <CardContent>
              <div className="grid grid-cols-3 gap-3 text-center">
                <Metric label="Requests" value={usageTotals.requests.toLocaleString()} />
                <Metric label="Tokens" value={usageTotals.tokens >= 1000 ? `${(usageTotals.tokens / 1000).toFixed(1)}k` : String(usageTotals.tokens)} />
                <Metric label="Est. cost" value={`$${usageTotals.cost.toFixed(2)}`} />
              </div>
              {(usage.data || []).length > 0 && (
                <div className="mt-3 space-y-1.5 border-t border-edge pt-3">
                  {Object.entries(
                    (usage.data || []).reduce<Record<string, number>>((acc, row) => ({ ...acc, [row.model || row.provider]: (acc[row.model || row.provider] || 0) + row.requests }), {})
                  ).slice(0, 4).map(([label, count]) => (
                    <div key={label} className="flex items-center justify-between text-[11.5px]">
                      <span className="truncate text-muted">{label}</span>
                      <span>{count} req</span>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><Sparkles size={14} className="text-accent" /> Recent generations</CardTitle></CardHeader>
            <CardContent className="space-y-2">
              {(generations.data || []).length === 0 && <p className="text-[12px] text-muted">No AI calls yet.</p>}
              {(generations.data || []).map((g) => (
                <div key={g.id} className="flex items-center gap-2 rounded-lg border border-edge/70 px-2 py-1.5 text-[11px]">
                  <span className={"h-1.5 w-1.5 shrink-0 rounded-full " + (g.status === "completed" ? "bg-success" : "bg-danger")} />
                  <span className="w-20 shrink-0 truncate text-muted">{titleCase(g.task)}</span>
                  <span className="min-w-0 flex-1 truncate">{g.model || g.provider_name}</span>
                  <span className="shrink-0 text-muted">{g.latency_ms}ms</span>
                  <span className="shrink-0 text-muted/70">{timeAgo(g.created_at)}</span>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>

      <ProviderDialog open={dialogOpen} onClose={() => setDialogOpen(false)} provider={editing} />
      <ConfirmDialog
        open={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && remove.mutate(deleteTarget.id)}
        title={`Remove ${deleteTarget?.name}?`}
        description="Routes pointing to it are cleared. Models discovered from it are deleted."
        confirmLabel="Remove provider"
        destructive
      />
    </>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div className="text-lg font-semibold tracking-tight">{value}</div>
      <div className="text-[10px] uppercase tracking-wider text-muted">{label}</div>
    </div>
  );
}

function ProviderCard({ provider, onEdit, onDelete }: { provider: Provider; onEdit: () => void; onDelete: () => void }) {
  const qc = useQueryClient();
  const [testing, setTesting] = useState(false);
  const [discovering, setDiscovering] = useState(false);
  const models = useQuery({ queryKey: ["models", provider.id], queryFn: () => api.get<ModelConfig[]>(`/providers/${provider.id}/models/stored`) });
  const status = provider.last_status as { ok?: boolean; latency_ms?: number; detail?: string; checked_at?: string } | undefined;

  async function test() {
    setTesting(true);
    try {
      const result = await api.post<ProviderTest>(`/providers/${provider.id}/test`, {});
      qc.invalidateQueries({ queryKey: ["providers"] });
      if (result.ok) toast.success("Connection OK", `${result.latency_ms}ms · ${result.detail}`);
      else toast.error("Connection failed", result.detail);
    } catch (err) {
      toast.error("Test failed", err instanceof ApiError ? err.message : String(err));
    } finally {
      setTesting(false);
    }
  }

  async function discover() {
    setDiscovering(true);
    try {
      const found = await api.post<ModelConfig[]>(`/providers/${provider.id}/models/discover`);
      qc.invalidateQueries({ queryKey: ["models", provider.id] });
      toast.success("Models discovered", `${found.length} model(s) available from ${provider.name}.`);
    } catch (err) {
      toast.error("Model discovery failed", err instanceof ApiError ? err.message : String(err));
    } finally {
      setDiscovering(false);
    }
  }

  async function toggle(enabled: boolean) {
    try {
      await api.patch(`/providers/${provider.id}`, { enabled });
      qc.invalidateQueries({ queryKey: ["providers"] });
    } catch (err) {
      toast.error("Could not update", err instanceof ApiError ? err.message : String(err));
    }
  }

  return (
    <Card>
      <CardContent className="space-y-2.5 p-4">
        <div className="flex items-start justify-between gap-2">
          <div className="flex min-w-0 items-center gap-2">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-edge bg-white/[0.03] text-accent">
              {provider.is_local ? <Cpu size={14} /> : <Cloud size={14} />}
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-1.5">
                <h3 className="truncate text-[13px] font-semibold">{provider.name}</h3>
                <Badge variant={provider.is_local ? "cyan" : "default"}>{provider.is_local ? "local" : "cloud"}</Badge>
              </div>
              <div className="truncate text-[10.5px] text-muted">{provider.base_url}</div>
            </div>
          </div>
          <Switch checked={provider.enabled} onChange={toggle} />
        </div>
        <div className="flex flex-wrap items-center gap-1.5 text-[10.5px]">
          <Badge variant="muted">{provider.kind.replace(/_/g, " ")}</Badge>
          {provider.has_api_key ? <Badge variant="muted">key {provider.api_key_hint}</Badge> : <Badge variant="warning">no key</Badge>}
          {status?.checked_at ? (
            <Badge variant={status.ok ? "success" : "danger"}>{status.ok ? `ok · ${status.latency_ms}ms` : "unreachable"}</Badge>
          ) : (
            <Badge variant="muted">not tested</Badge>
          )}
        </div>
        {(models.data || []).length > 0 && (
          <div className="flex flex-wrap gap-1">
            {models.data!.slice(0, 6).map((m) => (
              <span key={m.id} className="rounded-md border border-edge bg-white/[0.02] px-1.5 py-0.5 text-[9.5px] text-muted" title={JSON.stringify(m.capabilities)}>
                {m.model_name}
              </span>
            ))}
            {models.data!.length > 6 && <span className="text-[9.5px] text-muted">+{models.data!.length - 6}</span>}
          </div>
        )}
        <div className="flex items-center gap-1.5 pt-0.5">
          <Button size="sm" variant="secondary" onClick={test} disabled={testing}>
            <RefreshCw size={11} className={testing ? "animate-spin" : ""} /> Test
          </Button>
          <Button size="sm" variant="secondary" onClick={discover} disabled={discovering}>
            <Sparkles size={11} /> Discover models
          </Button>
          <Button size="sm" variant="ghost" onClick={onEdit}>Edit</Button>
          <Button size="sm" variant="ghost" className="ml-auto text-danger/70 hover:text-danger" onClick={onDelete}><Trash2 size={11} /></Button>
        </div>
      </CardContent>
    </Card>
  );
}

function RouteRow({ task, route, providers }: { task: TaskInfo; route?: TaskRoute; providers: Provider[] }) {
  const qc = useQueryClient();
  const [providerId, setProviderId] = useState(route?.provider_id || "");
  const [model, setModel] = useState(route?.model_name || "");
  const [fallbackId, setFallbackId] = useState(route?.fallback_provider_id || "");
  const [fallbackModel, setFallbackModel] = useState(route?.fallback_model || "");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setProviderId(route?.provider_id || "");
    setModel(route?.model_name || "");
    setFallbackId(route?.fallback_provider_id || "");
    setFallbackModel(route?.fallback_model || "");
  }, [route?.id, route?.provider_id, route?.model_name, route?.fallback_provider_id, route?.fallback_model]);

  async function save() {
    setSaving(true);
    try {
      await api.put("/routes", { task: task.key, provider_id: providerId || null, model_name: model, params: {}, fallback_provider_id: fallbackId || null, fallback_model: fallbackModel });
      qc.invalidateQueries({ queryKey: ["routes"] });
      toast.success(`${task.label} routed`);
    } catch (err) {
      toast.error("Could not save the route", err instanceof ApiError ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="grid grid-cols-[110px_1fr_1fr_auto] items-center gap-2 rounded-lg border border-edge/60 px-2 py-1.5 text-[11px]">
      <span className="truncate text-muted" title={task.label}>{task.label}</span>
      <div className="flex min-w-0 gap-1">
        <Select value={providerId} onChange={(e) => setProviderId(e.target.value)} className="h-7 min-w-0 flex-1 px-1.5 text-[11px]">
          <option value="">Default</option>
          {providers.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </Select>
        <Input value={model} onChange={(e) => setModel(e.target.value)} placeholder="model" className="h-7 min-w-0 flex-1 px-1.5 text-[11px]" />
      </div>
      <div className="flex min-w-0 gap-1">
        <Select value={fallbackId} onChange={(e) => setFallbackId(e.target.value)} className="h-7 min-w-0 flex-1 px-1.5 text-[11px]">
          <option value="">No fallback</option>
          {providers.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </Select>
        <Input value={fallbackModel} onChange={(e) => setFallbackModel(e.target.value)} placeholder="fallback model" className="h-7 min-w-0 flex-1 px-1.5 text-[11px]" />
      </div>
      <Button size="icon-sm" variant="ghost" onClick={save} disabled={saving} title="Save route">
        {saving ? <RefreshCw size={11} className="animate-spin" /> : <Check size={12} />}
      </Button>
    </div>
  );
}

function ProviderDialog({ open, onClose, provider }: { open: boolean; onClose: () => void; provider: Provider | null }) {
  const qc = useQueryClient();
  const presets = useQuery({ queryKey: ["provider-presets"], queryFn: () => api.get<ProviderPreset[]>("/providers/presets") });
  const [name, setName] = useState("");
  const [kind, setKind] = useState("openai_compatible");
  const [baseUrl, setBaseUrl] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [headers, setHeaders] = useState("{}");
  const [isLocal, setIsLocal] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) return;
    setName(provider?.name || "");
    setKind(provider?.kind || "openai_compatible");
    setBaseUrl(provider?.base_url || "");
    setApiKey("");
    setHeaders(JSON.stringify(provider?.headers || {}, null, 2));
    setIsLocal(provider?.is_local || false);
  }, [open, provider]);

  function applyPreset(preset: ProviderPreset) {
    setName(preset.name);
    setKind(preset.kind);
    setBaseUrl(preset.base_url);
    setIsLocal(preset.is_local);
    setApiKey("");
  }

  async function save() {
    let parsedHeaders: Record<string, string> = {};
    try {
      parsedHeaders = JSON.parse(headers || "{}");
    } catch {
      toast.error("Headers must be valid JSON");
      return;
    }
    setSaving(true);
    try {
      if (provider) {
        await api.patch(`/providers/${provider.id}`, {
          name, kind, base_url: baseUrl, headers: parsedHeaders, is_local: isLocal,
          ...(apiKey ? { api_key: apiKey } : {}),
        });
      } else {
        await api.post("/providers", { name, kind, base_url: baseUrl, api_key: apiKey, headers: parsedHeaders, is_local: isLocal });
      }
      qc.invalidateQueries({ queryKey: ["providers"] });
      toast.success(provider ? "Provider updated" : "Provider added", "Test the connection, then discover its models.");
      onClose();
    } catch (err) {
      toast.error("Could not save the provider", err instanceof ApiError ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog open={open} onClose={onClose} title={provider ? `Edit ${provider.name}` : "Add an AI provider"} description="Keys are encrypted on the server and never returned to the browser." size="lg">
      <div className="space-y-4">
        {!provider && (
          <div>
            <div className="field-label mb-1.5">Quick presets</div>
            <div className="grid max-h-44 grid-cols-2 gap-1.5 overflow-y-auto sm:grid-cols-3">
              {(presets.data || []).map((preset) => (
                <button key={preset.id} onClick={() => applyPreset(preset)} className="flex items-center gap-2 rounded-lg border border-edge bg-white/[0.02] px-2 py-1.5 text-left text-[11px] transition hover:border-accent/40 hover:bg-accent/[0.05]">
                  {preset.is_local ? <Cpu size={11} className="shrink-0 text-accent-2" /> : <Cloud size={11} className="shrink-0 text-accent" />}
                  <span className="truncate">{preset.name}</span>
                </button>
              ))}
            </div>
          </div>
        )}
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Display name"><Input value={name} onChange={(e) => setName(e.target.value)} placeholder="My OpenAI" /></Field>
          <Field label="API dialect">
            <Select value={kind} onChange={(e) => setKind(e.target.value)}>
              <option value="openai_compatible">OpenAI-compatible</option>
              <option value="anthropic">Anthropic Messages</option>
              <option value="gemini">Google Gemini</option>
            </Select>
          </Field>
        </div>
        <Field label="Base URL" hint="Examples: https://openrouter.ai/api/v1 · http://localhost:11434/v1 (Ollama) · http://localhost:1234/v1 (LM Studio)">
          <Input value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} placeholder="https://api.example.com/v1" />
        </Field>
        <Field label={provider?.has_api_key ? "API key (leave empty to keep the current one)" : "API key (optional for local endpoints)"}>
          <Input type="password" value={apiKey} onChange={(e) => setApiKey(e.target.value)} placeholder={provider?.has_api_key ? provider.api_key_hint : "sk-…"} autoComplete="off" />
        </Field>
        <div className="flex items-center justify-between rounded-xl border border-edge p-3">
          <div>
            <div className="text-[12px] font-medium">Local endpoint</div>
            <div className="text-[10.5px] text-muted">Marks the provider as local (privacy mode, no cloud consent needed).</div>
          </div>
          <Switch checked={isLocal} onChange={setIsLocal} />
        </div>
        <details className="rounded-xl border border-edge p-3">
          <summary className="cursor-pointer text-[11.5px] text-muted">Custom headers (JSON)</summary>
          <Textarea rows={3} value={headers} onChange={(e) => setHeaders(e.target.value)} className="mt-2 font-mono text-[11px]" />
        </details>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button onClick={save} disabled={!name.trim() || !baseUrl.trim() || saving}>{saving ? "Saving…" : provider ? "Save provider" : "Add provider"}</Button>
        </div>
      </div>
    </Dialog>
  );
}
