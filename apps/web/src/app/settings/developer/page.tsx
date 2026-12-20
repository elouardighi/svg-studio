"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, KeyRound, Plus, Trash2, Webhook as WebhookIcon } from "lucide-react";
import { useState } from "react";
import { api, ApiError, API_URL } from "@/lib/api";
import type { ApiKey, Webhook } from "@/lib/types";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ConfirmDialog, Dialog } from "@/components/ui/dialog";
import { PageHeader } from "@/components/ui/feedback";
import { Field, Input } from "@/components/ui/input";
import { timeAgo } from "@/lib/utils";
import { toast } from "@/stores/toast";

interface CreatedKey extends ApiKey { key: string }
interface CreatedWebhook { webhook: Webhook; secret: string }

export default function DeveloperPage() {
  return (
    <AppShell>
      <Developer />
    </AppShell>
  );
}

function Developer() {
  const qc = useQueryClient();
  const keys = useQuery({ queryKey: ["api-keys"], queryFn: () => api.get<ApiKey[]>("/api-keys") });
  const webhooks = useQuery({ queryKey: ["webhooks"], queryFn: () => api.get<Webhook[]>("/webhooks") });
  const [keyOpen, setKeyOpen] = useState(false);
  const [keyName, setKeyName] = useState("");
  const [keyScopes, setKeyScopes] = useState("read, write");
  const [createdKey, setCreatedKey] = useState<CreatedKey | null>(null);
  const [hookOpen, setHookOpen] = useState(false);
  const [hookUrl, setHookUrl] = useState("");
  const [hookEvents, setHookEvents] = useState("render.completed");
  const [createdHook, setCreatedHook] = useState<CreatedWebhook | null>(null);
  const [revokeTarget, setRevokeTarget] = useState<ApiKey | null>(null);
  const [deleteHook, setDeleteHook] = useState<Webhook | null>(null);

  const createKey = useMutation({
    mutationFn: () => api.post<CreatedKey>("/api-keys", { name: keyName, scopes: keyScopes.split(",").map((s) => s.trim()).filter(Boolean) }),
    onSuccess: (data) => {
      qc.invalidateQueries({ queryKey: ["api-keys"] });
      setCreatedKey(data);
      setKeyOpen(false);
      setKeyName("");
    },
    onError: (err) => toast.error("Could not create the key", err instanceof ApiError ? err.message : String(err)),
  });

  const revokeKey = useMutation({
    mutationFn: (id: string) => api.del(`/api-keys/${id}`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["api-keys"] }); toast.success("API key revoked"); },
  });

  const createHook = useMutation({
    mutationFn: () => api.post<CreatedWebhook>("/webhooks", { url: hookUrl, events: hookEvents.split(",").map((s) => s.trim()).filter(Boolean) }),
    onSuccess: (data) => {
      qc.invalidateQueries({ queryKey: ["webhooks"] });
      setCreatedHook(data);
      setHookOpen(false);
      setHookUrl("");
    },
    onError: (err) => toast.error("Could not add the webhook", err instanceof ApiError ? err.message : String(err)),
  });

  const removeHook = useMutation({
    mutationFn: (id: string) => api.del(`/webhooks/${id}`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["webhooks"] }); toast.success("Webhook removed"); },
  });

  return (
    <>
      <PageHeader title="Developer" description="Build on SVG Studio with API keys, webhooks and the versioned REST API." />

      <div className="grid gap-5 xl:grid-cols-[1.5fr_1fr]">
        <div className="space-y-4">
          <Card>
            <CardHeader className="flex-row items-center justify-between">
              <CardTitle className="flex items-center gap-2"><KeyRound size={14} className="text-accent" /> API keys</CardTitle>
              <Button size="sm" onClick={() => setKeyOpen(true)}><Plus size={12} /> Create key</Button>
            </CardHeader>
            <CardContent className="space-y-2">
              {createdKey && (
                <div className="rounded-xl border border-success/25 bg-success/[0.05] p-3">
                  <div className="mb-1 flex items-center gap-1.5 text-[11.5px] font-medium text-success"><Check size={12} /> Copy this key now - it is shown once</div>
                  <div className="flex items-center gap-2">
                    <code className="min-w-0 flex-1 truncate rounded bg-black/30 px-2 py-1 font-mono text-[11px]">{createdKey.key}</code>
                    <Button size="icon-sm" variant="secondary" onClick={() => { navigator.clipboard.writeText(createdKey.key); toast.success("Copied"); }}><Copy size={11} /></Button>
                    <Button size="icon-sm" variant="ghost" onClick={() => setCreatedKey(null)}>×</Button>
                  </div>
                </div>
              )}
              {keys.isLoading && <div className="h-16 animate-pulse rounded-lg bg-white/[0.03]" />}
              {(keys.data || []).length === 0 && !keys.isLoading && <p className="py-2 text-[12px] text-muted">No API keys. Create one to call the REST API from scripts or CI.</p>}
              {(keys.data || []).map((k) => (
                <div key={k.id} className="flex items-center gap-2 rounded-lg border border-edge px-2.5 py-2 text-[11.5px]">
                  <span className="font-medium">{k.name}</span>
                  <code className="text-[10.5px] text-muted">{k.prefix}…</code>
                  <div className="flex gap-1">{k.scopes.map((s) => <Badge key={s} variant="muted">{s}</Badge>)}</div>
                  <span className="ml-auto text-[10.5px] text-muted">{k.revoked_at ? "revoked" : k.last_used_at ? `used ${timeAgo(k.last_used_at)}` : "never used"}</span>
                  {!k.revoked_at && <Button size="icon-sm" variant="ghost" className="text-danger/60 hover:text-danger" onClick={() => setRevokeTarget(k)}><Trash2 size={11} /></Button>}
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex-row items-center justify-between">
              <CardTitle className="flex items-center gap-2"><WebhookIcon size={14} className="text-accent-2" /> Webhooks</CardTitle>
              <Button size="sm" variant="secondary" onClick={() => setHookOpen(true)}><Plus size={12} /> Add webhook</Button>
            </CardHeader>
            <CardContent className="space-y-2">
              {createdHook && (
                <div className="rounded-xl border border-success/25 bg-success/[0.05] p-3 text-[11.5px]">
                  <div className="font-medium text-success">Signing secret (shown once)</div>
                  <code className="mt-1 block truncate rounded bg-black/30 px-2 py-1 font-mono text-[11px]">{createdHook.secret}</code>
                  <div className="mt-1 text-[10.5px] text-muted">Verify deliveries with HMAC-SHA256 over the raw body, header X-SVG-Signature.</div>
                </div>
              )}
              {(webhooks.data || []).length === 0 && <p className="py-2 text-[12px] text-muted">No webhooks. Get a POST when a render completes, signed with your secret.</p>}
              {(webhooks.data || []).map((h) => (
                <div key={h.id} className="flex items-center gap-2 rounded-lg border border-edge px-2.5 py-2 text-[11.5px]">
                  <span className="min-w-0 flex-1 truncate font-mono text-[10.5px]">{h.url}</span>
                  {h.events.map((e) => <Badge key={e} variant="muted">{e}</Badge>)}
                  <Button size="icon-sm" variant="ghost" className="text-danger/60 hover:text-danger" onClick={() => setDeleteHook(h)}><Trash2 size={11} /></Button>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader><CardTitle>REST API</CardTitle></CardHeader>
          <CardContent className="space-y-3 text-[11.5px] leading-relaxed text-muted">
            <div>
              <div className="mb-1 font-medium text-ink">Base URL</div>
              <code className="block rounded bg-black/30 px-2 py-1 font-mono text-[10.5px]">{API_URL}/api/v1</code>
            </div>
            <div>
              <div className="mb-1 font-medium text-ink">Authentication</div>
              <code className="block whitespace-pre-wrap rounded bg-black/30 px-2 py-1 font-mono text-[10px]">{`Authorization: Bearer <jwt or api key>\n# or\nX-API-Key: svg_...`}</code>
            </div>
            <div>
              <div className="mb-1 font-medium text-ink">Core resources</div>
              projects · scenes · series · episodes · characters · memories · assets · providers · models · mcp · generations · renders · exports · templates
            </div>
            <div>
              <div className="mb-1 font-medium text-ink">Interactive docs</div>
              <a href={`${API_URL}/docs`} target="_blank" rel="noreferrer" className="text-accent hover:underline">{API_URL}/docs</a>
              <span className="text-muted"> (Swagger UI, full OpenAPI schema)</span>
            </div>
            <div>
              <div className="mb-1 font-medium text-ink">Rate limit</div>
              120 requests / minute per key by default (configurable server-side).
            </div>
          </CardContent>
        </Card>
      </div>

      <Dialog open={keyOpen} onClose={() => setKeyOpen(false)} title="Create API key">
        <div className="space-y-3">
          <Field label="Name"><Input value={keyName} onChange={(e) => setKeyName(e.target.value)} placeholder="CI pipeline" /></Field>
          <Field label="Scopes (comma separated)"><Input value={keyScopes} onChange={(e) => setKeyScopes(e.target.value)} placeholder="read, write" /></Field>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setKeyOpen(false)}>Cancel</Button>
            <Button onClick={() => createKey.mutate()} disabled={!keyName.trim() || createKey.isPending}>{createKey.isPending ? "Creating…" : "Create key"}</Button>
          </div>
        </div>
      </Dialog>

      <Dialog open={hookOpen} onClose={() => setHookOpen(false)} title="Add webhook" description="Signed POST deliveries for render events.">
        <div className="space-y-3">
          <Field label="Endpoint URL" hint="Must be a public http(s) address."><Input value={hookUrl} onChange={(e) => setHookUrl(e.target.value)} placeholder="https://example.com/hooks/svgstudio" /></Field>
          <Field label="Events (comma separated)"><Input value={hookEvents} onChange={(e) => setHookEvents(e.target.value)} placeholder="render.completed" /></Field>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setHookOpen(false)}>Cancel</Button>
            <Button onClick={() => createHook.mutate()} disabled={!hookUrl.trim() || createHook.isPending}>{createHook.isPending ? "Adding…" : "Add webhook"}</Button>
          </div>
        </div>
      </Dialog>

      <ConfirmDialog open={!!revokeTarget} onClose={() => setRevokeTarget(null)} onConfirm={() => revokeTarget && revokeKey.mutate(revokeTarget.id)} title={`Revoke "${revokeTarget?.name}"?`} description="Clients using this key stop working immediately." confirmLabel="Revoke key" destructive />
      <ConfirmDialog open={!!deleteHook} onClose={() => setDeleteHook(null)} onConfirm={() => deleteHook && removeHook.mutate(deleteHook.id)} title="Remove this webhook?" description="No further deliveries will be sent." confirmLabel="Remove" destructive />
    </>
  );
}
