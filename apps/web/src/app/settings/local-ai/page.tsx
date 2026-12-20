"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Cpu, Gauge, Plus, RefreshCw, ShieldCheck, Sparkles, WifiOff } from "lucide-react";
import { useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { Generation, ModelConfig, Provider, TaskRoute } from "@/lib/types";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { EmptyState, PageHeader } from "@/components/ui/feedback";
import { Field, Input, Select } from "@/components/ui/input";
import { toast } from "@/stores/toast";

interface TaskInfo { key: string; label: string }
interface ProviderTest { ok: boolean; latency_ms: number; detail: string }

const LOCAL_PRESETS = [
  { id: "ollama", name: "Ollama", url: "http://localhost:11434/v1", hint: "ollama serve" },
  { id: "lmstudio", name: "LM Studio", url: "http://localhost:1234/v1", hint: "Start the local server in LM Studio" },
  { id: "llamacpp", name: "llama.cpp", url: "http://localhost:8080/v1", hint: "llama-server -m model.gguf" },
  { id: "localai", name: "LocalAI", url: "http://localhost:8080/v1", hint: "local-ai run" },
  { id: "vllm", name: "vLLM", url: "http://localhost:8000/v1", hint: "vllm serve model" },
  { id: "custom", name: "Custom endpoint", url: "", hint: "Any OpenAI-compatible localhost server" },
];

const MODES = [
  { id: "local", label: "Local only", description: "Every task routes to your local server. Nothing leaves the machine." },
  { id: "hybrid", label: "Hybrid", description: "You decide per task: local for cheap jobs, cloud for the hard ones." },
  { id: "cloud", label: "Cloud only", description: "Every task routes to a cloud provider." },
  { id: "auto", label: "Automatic", description: "Routes are cleared: the first enabled provider handles everything, with fallbacks." },
];

export default function LocalAIPage() {
  return (
    <AppShell>
      <LocalAI />
    </AppShell>
  );
}

function LocalAI() {
  const qc = useQueryClient();
  const providers = useQuery({ queryKey: ["providers"], queryFn: () => api.get<Provider[]>("/providers") });
  const tasks = useQuery({ queryKey: ["tasks"], queryFn: () => api.get<TaskInfo[]>("/tasks") });
  const routes = useQuery({ queryKey: ["routes"], queryFn: () => api.get<TaskRoute[]>("/routes") });
  const generations = useQuery({ queryKey: ["generations"], queryFn: () => api.get<Generation[]>("/generations?limit=30") });
  const [addOpen, setAddOpen] = useState(false);
  const [mode, setMode] = useState("hybrid");
  const [applying, setApplying] = useState(false);
  const locals = (providers.data || []).filter((p) => p.is_local);

  async function applyMode() {
    setApplying(true);
    try {
      const allTasks = tasks.data || [];
      if (mode === "auto") {
        for (const task of allTasks) await api.del(`/routes/${task.key}`);
        toast.success("Automatic routing", "Task routes cleared. The first enabled provider is used.");
      } else if (mode === "local" || mode === "cloud") {
        const pool = mode === "local" ? locals : (providers.data || []).filter((p) => !p.is_local);
        if (!pool.length) {
          toast.error(mode === "local" ? "No local provider" : "No cloud provider", "Add one first.");
          return;
        }
        const provider = pool[0];
        const models = await api.get<ModelConfig[]>(`/providers/${provider.id}/models/stored`);
        const model = models[0]?.model_name || "";
        if (!model) {
          toast.error("No model discovered", `Run model discovery on ${provider.name} first.`);
          return;
        }
        for (const task of allTasks) {
          await api.put("/routes", { task: task.key, provider_id: provider.id, model_name: model, params: {} });
        }
        toast.success(`${mode === "local" ? "Local" : "Cloud"} routing applied`, `${allTasks.length} tasks → ${provider.name} / ${model}`);
      } else {
        toast.info("Hybrid mode", "Routes are untouched - assign models per task in AI providers.");
        return;
      }
      qc.invalidateQueries({ queryKey: ["routes"] });
    } catch (err) {
      toast.error("Could not apply the mode", err instanceof ApiError ? err.message : String(err));
    } finally {
      setApplying(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Local AI"
        description="Run models on your own machine with Ollama, LM Studio, llama.cpp, LocalAI or vLLM."
        actions={<Button onClick={() => setAddOpen(true)}><Plus size={15} /> Add local endpoint</Button>}
      />

      <div className="grid gap-5 xl:grid-cols-[1.55fr_1fr]">
        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><Cpu size={14} className="text-accent-2" /> Local endpoints</CardTitle></CardHeader>
            <CardContent className="space-y-2.5">
              {locals.length === 0 ? (
                <EmptyState icon={<Cpu size={16} />} title="No local endpoint" description="Start Ollama or LM Studio, then add its address (for example http://localhost:11434/v1)." action={<Button size="sm" onClick={() => setAddOpen(true)}>Add endpoint</Button>} />
              ) : (
                locals.map((p) => <LocalProviderCard key={p.id} provider={p} tasks={tasks.data || []} generations={generations.data || []} />)
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><ShieldCheck size={14} className="text-success" /> Privacy</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-[12px] leading-relaxed text-muted">
              <p>Projects, memories and renders live on this machine. Data only leaves it when a task is routed to a cloud provider.</p>
              <p>Memories are never sent to a cloud provider without your explicit consent, and API keys are encrypted at rest and never sent to the browser.</p>
              <div className="flex items-center gap-2 rounded-lg border border-edge p-2.5 text-[11px]">
                <WifiOff size={12} className="shrink-0 text-accent-2" />
                Offline operation works with any local model for planning, scripts and scene generation; narration falls back to local TTS when available.
              </div>
            </CardContent>
          </Card>
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2"><Gauge size={14} className="text-accent" /> Routing mode</CardTitle>
              <p className="text-[11.5px] leading-relaxed text-muted">Applies real changes to your task routes - no cosmetic setting.</p>
            </CardHeader>
            <CardContent className="space-y-2">
              {MODES.map((m) => (
                <button key={m.id} onClick={() => setMode(m.id)} className={"w-full rounded-xl border p-3 text-left transition " + (mode === m.id ? "border-accent/45 bg-accent/[0.07]" : "border-edge hover:border-white/20")}>
                  <div className="flex items-center gap-2 text-[12.5px] font-medium">
                    {m.label}
                    {mode === m.id && <Check size={12} className="text-accent" />}
                    {m.id === "local" && routes.data?.length ? <Badge variant="muted" className="ml-auto">{routes.data.length} routes</Badge> : null}
                  </div>
                  <p className="mt-0.5 text-[11px] leading-relaxed text-muted">{m.description}</p>
                </button>
              ))}
              <Button className="w-full" onClick={applyMode} disabled={applying}>
                {applying ? <RefreshCw size={13} className="animate-spin" /> : <Sparkles size={13} />} Apply {MODES.find((m) => m.id === mode)?.label.toLowerCase()}
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle>Configured routes</CardTitle></CardHeader>
            <CardContent className="space-y-1.5">
              {(routes.data || []).length === 0 && <p className="text-[11.5px] text-muted">No explicit routes: the first enabled provider is used for every task.</p>}
              {(routes.data || []).slice(0, 10).map((r) => (
                <div key={r.id} className="flex items-center justify-between text-[11px]">
                  <span className="text-muted">{r.task.replace(/_/g, " ")}</span>
                  <span className="max-w-[55%] truncate font-mono text-[10.5px]">{r.model_name || "default"}</span>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>

      <AddLocalDialog open={addOpen} onClose={() => setAddOpen(false)} />
    </>
  );
}

function LocalProviderCard({ provider, tasks, generations }: { provider: Provider; tasks: TaskInfo[]; generations: Generation[] }) {
  const qc = useQueryClient();
  const [testing, setTesting] = useState(false);
  const [routing, setRouting] = useState(false);
  const models = useQuery({ queryKey: ["models", provider.id], queryFn: () => api.get<ModelConfig[]>(`/providers/${provider.id}/models/stored`) });
  const status = provider.last_status as { ok?: boolean; latency_ms?: number; detail?: string; checked_at?: string } | undefined;
  const latest = generations.find((g) => g.provider_name === provider.name);
  const tokPerSec = latest && latest.latency_ms > 0 && latest.completion_tokens > 0 ? (latest.completion_tokens / (latest.latency_ms / 1000)).toFixed(1) : null;

  async function test() {
    setTesting(true);
    try {
      const result = await api.post<ProviderTest>(`/providers/${provider.id}/test`, {});
      qc.invalidateQueries({ queryKey: ["providers"] });
      if (result.ok) toast.success("Local endpoint reachable", `${result.latency_ms}ms`);
      else toast.error("Cannot reach the endpoint", result.detail);
    } catch (err) {
      toast.error("Test failed", err instanceof ApiError ? err.message : String(err));
    } finally {
      setTesting(false);
    }
  }

  async function discover() {
    try {
      const found = await api.post<ModelConfig[]>(`/providers/${provider.id}/models/discover`);
      qc.invalidateQueries({ queryKey: ["models", provider.id] });
      toast.success("Models discovered", `${found.length} local model(s).`);
    } catch (err) {
      toast.error("Discovery failed", err instanceof ApiError ? err.message : String(err));
    }
  }

  async function routeAll(modelName: string) {
    setRouting(true);
    try {
      for (const task of tasks) await api.put("/routes", { task: task.key, provider_id: provider.id, model_name: modelName, params: {} });
      qc.invalidateQueries({ queryKey: ["routes"] });
      toast.success("All tasks routed locally", `${tasks.length} tasks → ${modelName}`);
    } catch (err) {
      toast.error("Could not route tasks", err instanceof ApiError ? err.message : String(err));
    } finally {
      setRouting(false);
    }
  }

  return (
    <div className="rounded-xl border border-edge bg-white/[0.02] p-3.5">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="flex items-center gap-1.5">
            <span className="truncate text-[13px] font-semibold">{provider.name}</span>
            <Badge variant="cyan">local</Badge>
            {status?.checked_at && <Badge variant={status.ok ? "success" : "danger"}>{status.ok ? `${status.latency_ms}ms` : "offline"}</Badge>}
            {tokPerSec && <Badge variant="muted">{tokPerSec} tok/s</Badge>}
          </div>
          <div className="mt-0.5 truncate font-mono text-[10.5px] text-muted">{provider.base_url}</div>
        </div>
        <div className="flex shrink-0 gap-1">
          <Button size="sm" variant="secondary" onClick={test} disabled={testing}>
            <RefreshCw size={11} className={testing ? "animate-spin" : ""} /> Test
          </Button>
          <Button size="sm" variant="secondary" onClick={discover}><Sparkles size={11} /> Models</Button>
        </div>
      </div>
      {(models.data || []).length > 0 ? (
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          {models.data!.map((m) => (
            <button
              key={m.id}
              onClick={() => routeAll(m.model_name)}
              disabled={routing}
              title="Route every task to this model"
              className="group flex items-center gap-1 rounded-md border border-edge bg-white/[0.02] px-2 py-1 text-[10.5px] text-muted transition hover:border-accent/40 hover:text-ink"
            >
              {m.model_name}
              <Sparkles size={9} className="opacity-0 transition group-hover:opacity-100" />
            </button>
          ))}
        </div>
      ) : (
        <p className="mt-2 text-[10.5px] text-muted">No models discovered yet. Start the server and click Models.</p>
      )}
    </div>
  );
}

function AddLocalDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const qc = useQueryClient();
  const [name, setName] = useState("Ollama");
  const [url, setUrl] = useState("http://localhost:11434/v1");
  const [presetId, setPresetId] = useState("ollama");
  const [saving, setSaving] = useState(false);

  function choose(id: string) {
    const preset = LOCAL_PRESETS.find((p) => p.id === id)!;
    setPresetId(id);
    setName(preset.name);
    setUrl(preset.url);
  }

  async function save() {
    setSaving(true);
    try {
      await api.post("/providers", { name, kind: "openai_compatible", base_url: url, is_local: true, api_key: "", headers: {} });
      qc.invalidateQueries({ queryKey: ["providers"] });
      toast.success("Local endpoint added", "Test it, then discover its models.");
      onClose();
    } catch (err) {
      toast.error("Could not add the endpoint", err instanceof ApiError ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog open={open} onClose={onClose} title="Add a local AI endpoint" description="Any OpenAI-compatible server on localhost or your LAN.">
      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
          {LOCAL_PRESETS.map((p) => (
            <button key={p.id} onClick={() => choose(p.id)} className={"rounded-lg border px-2 py-1.5 text-left text-[11px] transition " + (presetId === p.id ? "border-accent/50 bg-accent/[0.08] text-ink" : "border-edge text-muted hover:text-ink")}>
              <div className="font-medium">{p.name}</div>
              <div className="truncate text-[9px] text-muted">{p.hint}</div>
            </button>
          ))}
        </div>
        <Field label="Name"><Input value={name} onChange={(e) => setName(e.target.value)} /></Field>
        <Field label="Base URL" hint="Must end with /v1 for OpenAI-compatible servers."><Input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="http://localhost:11434/v1" /></Field>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button onClick={save} disabled={!name.trim() || !url.trim() || saving}>{saving ? "Adding…" : "Add endpoint"}</Button>
        </div>
      </div>
    </Dialog>
  );
}
