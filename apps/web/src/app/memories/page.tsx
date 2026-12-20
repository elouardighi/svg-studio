"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Calendar, Film, Lock, MapPin, MemoryStick, Pencil, Plus, Search, Trash2, Upload } from "lucide-react";
import { useRouter } from "next/navigation";
import { useMemo, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { Asset, Memory, StoryResult } from "@/lib/types";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ConfirmDialog, Dialog } from "@/components/ui/dialog";
import { EmptyState, PageHeader } from "@/components/ui/feedback";
import { Field, Input, Select, Textarea } from "@/components/ui/input";
import { Switch } from "@/components/ui/controls";
import { titleCase } from "@/lib/utils";
import { toast } from "@/stores/toast";

const MOODS = ["love", "nostalgia", "happy", "hope", "calm", "sad", "cinematic", "dreamy"];

interface MemoryForm {
  title: string;
  happened_on: string;
  location: string;
  description: string;
  text: string;
  tags: string;
  people: string;
  mood: string;
  is_private: boolean;
  media: Record<string, unknown>[];
}

const EMPTY_FORM: MemoryForm = {
  title: "", happened_on: "", location: "", description: "", text: "",
  tags: "", people: "", mood: "nostalgia", is_private: true, media: [],
};

export default function MemoriesPage() {
  return (
    <AppShell>
      <Memories />
    </AppShell>
  );
}

function Memories() {
  const router = useRouter();
  const qc = useQueryClient();
  const memoriesQuery = useQuery({ queryKey: ["memories"], queryFn: () => api.get<Memory[]>("/memories") });
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<Memory | null>(null);
  const [form, setForm] = useState<MemoryForm>(EMPTY_FORM);
  const [deleteTarget, setDeleteTarget] = useState<Memory | null>(null);
  const [makingScenes, setMakingScenes] = useState(false);
  const [consent, setConsent] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  const filtered = useMemo(() => {
    const list = memoriesQuery.data || [];
    if (!search.trim()) return list;
    const q = search.toLowerCase();
    return list.filter((m) => [m.title, m.description, m.text, m.location, ...(m.tags || [])].join(" ").toLowerCase().includes(q));
  }, [memoriesQuery.data, search]);

  function openCreate() {
    setEditing(null);
    setForm(EMPTY_FORM);
    setDialogOpen(true);
  }

  function openEdit(m: Memory) {
    setEditing(m);
    setForm({
      title: m.title, happened_on: m.happened_on || "", location: m.location, description: m.description,
      text: m.text, tags: (m.tags || []).join(", "), people: (m.people || []).join(", "),
      mood: m.mood, is_private: m.is_private, media: m.media || [],
    });
    setDialogOpen(true);
  }

  const save = useMutation({
    mutationFn: async () => {
      const payload = {
        title: form.title.trim(),
        happened_on: form.happened_on || null,
        location: form.location,
        description: form.description,
        text: form.text,
        tags: form.tags.split(",").map((t) => t.trim()).filter(Boolean),
        people: form.people.split(",").map((t) => t.trim()).filter(Boolean),
        mood: form.mood,
        is_private: form.is_private,
        media: form.media,
      };
      return editing ? api.patch<Memory>(`/memories/${editing.id}`, payload) : api.post<Memory>("/memories", payload);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["memories"] });
      setDialogOpen(false);
      toast.success(editing ? "Memory updated" : "Memory saved");
    },
    onError: (err) => toast.error("Could not save", err instanceof ApiError ? err.message : String(err)),
  });

  const remove = useMutation({
    mutationFn: (id: string) => api.del(`/memories/${id}`),
    onSuccess: (_data, id) => {
      qc.invalidateQueries({ queryKey: ["memories"] });
      setSelected((ids) => ids.filter((x) => x !== id));
      toast.success("Memory deleted");
    },
  });

  async function uploadMedia(file: File) {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("kind", "media");
    try {
      const asset = await api.upload<Asset>("/assets/upload", fd);
      setForm((f) => ({ ...f, media: [...f.media, { asset_id: asset.id, name: asset.name, mime: asset.mime }] }));
      toast.success("Media attached", asset.name);
    } catch (err) {
      toast.error("Upload failed", err instanceof ApiError ? err.message : String(err));
    }
  }

  async function makeScenes() {
    if (!selected.length) return;
    setMakingScenes(true);
    try {
      const result = await api.post<StoryResult>("/memories/to-scenes", { memory_ids: selected, style: "nostalgic", consent_cloud: consent });
      setSelected([]);
      toast.success("Story created from memories", result.warnings?.[0] || `${result.engine} engine`);
      router.push(`/projects/${result.project_id}`);
    } catch (err) {
      toast.error("Could not build the story", err instanceof ApiError ? err.message : String(err));
    } finally {
      setMakingScenes(false);
    }
  }

  return (
    <>
      <PageHeader title="Memory shelf" description="Private moments you can turn into scenes. Memories never leave this machine unless you explicitly select them and allow it." actions={<Button onClick={openCreate}><Plus size={15} /> New memory</Button>} />

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div className="relative min-w-[220px] flex-1">
          <Search size={13} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
          <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search memories, places, tags…" className="pl-8" />
        </div>
        {selected.length > 0 && (
          <div className="flex items-center gap-2 rounded-xl border border-accent/25 bg-accent/[0.06] px-2.5 py-1">
            <span className="text-[11.5px] text-accent">{selected.length} selected</span>
            <label className="flex items-center gap-1.5 text-[10.5px] text-muted">
              <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="accent-[#a78bfa]" /> allow cloud AI
            </label>
            <Button size="sm" onClick={makeScenes} disabled={makingScenes}>
              <Film size={12} /> {makingScenes ? "Building…" : "Make scenes"}
            </Button>
          </div>
        )}
      </div>

      {memoriesQuery.isLoading ? (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{[0, 1, 2, 3, 4, 5].map((i) => <Card key={i} className="h-40 animate-pulse" />)}</div>
      ) : filtered.length === 0 ? (
        <EmptyState icon={<MemoryStick size={18} />} title={search ? "No memories match" : "The shelf is empty"} description="Save a moment - a trip, a person, a feeling - and let AI turn it into scenes later." action={<Button size="sm" onClick={openCreate}><Plus size={13} /> Add the first memory</Button>} />
      ) : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((m) => {
            const checked = selected.includes(m.id);
            return (
              <Card key={m.id} className={"group transition " + (checked ? "border-accent/45 shadow-glow" : "hover:border-white/15")}>
                <CardContent className="flex h-full flex-col gap-2 p-4">
                  <div className="flex items-start gap-2">
                    <input type="checkbox" checked={checked} onChange={(e) => setSelected((ids) => (e.target.checked ? [...ids, m.id] : ids.filter((x) => x !== m.id)))} className="mt-1 accent-[#a78bfa]" />
                    <div className="min-w-0 flex-1">
                      <h3 className="truncate text-[13px] font-semibold">{m.title}</h3>
                      <div className="mt-0.5 flex flex-wrap items-center gap-2 text-[10.5px] text-muted">
                        {m.happened_on && <span className="flex items-center gap-1"><Calendar size={9} />{m.happened_on}</span>}
                        {m.location && <span className="flex items-center gap-1"><MapPin size={9} />{m.location}</span>}
                        {m.is_private && <span className="flex items-center gap-1"><Lock size={9} />private</span>}
                      </div>
                    </div>
                    <Badge variant="muted" className="capitalize">{m.mood}</Badge>
                  </div>
                  {(m.text || m.description) && <p className="line-clamp-3 text-[11.5px] leading-relaxed text-muted">{m.text || m.description}</p>}
                  {m.tags?.length > 0 && <div className="flex flex-wrap gap-1">{m.tags.slice(0, 4).map((t) => <span key={t} className="rounded-full bg-white/[0.04] px-2 py-0.5 text-[9.5px] text-muted">#{t}</span>)}</div>}
                  <div className="mt-auto flex items-center gap-1 pt-1 opacity-60 transition group-hover:opacity-100">
                    <Button variant="ghost" size="icon-sm" onClick={() => openEdit(m)} title="Edit"><Pencil size={12} /></Button>
                    <Button variant="ghost" size="icon-sm" className="text-danger/70 hover:text-danger" onClick={() => setDeleteTarget(m)} title="Delete"><Trash2 size={12} /></Button>
                    {m.media?.length > 0 && <span className="ml-auto text-[9.5px] text-muted">{m.media.length} media</span>}
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      <Dialog open={dialogOpen} onClose={() => setDialogOpen(false)} title={editing ? "Edit memory" : "New memory"} description="The more real detail you add, the better the scenes." size="lg">
        <div className="space-y-3.5">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Title"><Input autoFocus value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="The night in Lisbon" /></Field>
            <Field label="Date"><Input type="date" value={form.happened_on} onChange={(e) => setForm({ ...form, happened_on: e.target.value })} /></Field>
            <Field label="Location"><Input value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} placeholder="Lisbon, Portugal" /></Field>
            <Field label="Mood"><Select value={form.mood} onChange={(e) => setForm({ ...form, mood: e.target.value })}>{MOODS.map((m) => <option key={m} value={m}>{titleCase(m)}</option>)}</Select></Field>
          </div>
          <Field label="The story"><Textarea rows={4} value={form.text} onChange={(e) => setForm({ ...form, text: e.target.value })} placeholder="What happened, how it felt, who was there…" /></Field>
          <Field label="Short description"><Input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="People (comma separated)"><Input value={form.people} onChange={(e) => setForm({ ...form, people: e.target.value })} placeholder="Maya, Sam" /></Field>
            <Field label="Tags"><Input value={form.tags} onChange={(e) => setForm({ ...form, tags: e.target.value })} placeholder="travel, first trip" /></Field>
          </div>
          <div className="flex items-center justify-between rounded-xl border border-edge p-3">
            <div>
              <div className="text-[12px] font-medium">Keep this memory private</div>
              <div className="text-[10.5px] text-muted">It is only sent to AI when you select it and allow it.</div>
            </div>
            <Switch checked={form.is_private} onChange={(v) => setForm({ ...form, is_private: v })} />
          </div>
          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <span className="field-label">Attached media</span>
              <Button variant="secondary" size="sm" onClick={() => fileRef.current?.click()}><Upload size={11} /> Add file</Button>
              <input ref={fileRef} type="file" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) uploadMedia(f); e.target.value = ""; }} />
            </div>
            {form.media.length ? (
              <div className="flex flex-wrap gap-1.5">{form.media.map((m, i) => <Badge key={i} variant="muted">{String(m.name || m.asset_id)}</Badge>)}</div>
            ) : <p className="text-[11px] text-muted">Images, audio or documents stored in your asset library.</p>}
          </div>
          <div className="flex justify-end gap-2 pt-1">
            <Button variant="ghost" onClick={() => setDialogOpen(false)}>Cancel</Button>
            <Button onClick={() => save.mutate()} disabled={!form.title.trim() || save.isPending}>{save.isPending ? "Saving…" : editing ? "Save changes" : "Save memory"}</Button>
          </div>
        </div>
      </Dialog>

      <ConfirmDialog
        open={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && remove.mutate(deleteTarget.id)}
        title={`Delete "${deleteTarget?.title}"?`}
        description="The memory is removed permanently from your shelf."
        confirmLabel="Delete"
        destructive
      />
    </>
  );
}
