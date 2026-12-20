"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Palette, Pencil, Plus, RefreshCw, Sparkles, Trash2, Users } from "lucide-react";
import { useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { Character, Series } from "@/lib/types";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ConfirmDialog, Dialog } from "@/components/ui/dialog";
import { EmptyState, PageHeader } from "@/components/ui/feedback";
import { Field, Input, Select, Textarea } from "@/components/ui/input";
import { titleCase } from "@/lib/utils";
import { toast } from "@/stores/toast";

const HAIR_STYLES = ["short", "long", "bun", "curly", "side", "bald"];
const EXPRESSIONS = ["neutral", "happy", "sad", "surprised", "thinking", "wink", "love"];

interface CharacterForm {
  name: string;
  role: string;
  description: string;
  personality: string;
  series_id: string;
  hair_style: string;
  expression: string;
  skin: string;
  hair: string;
  shirt: string;
  pants: string;
  accent: string;
  hint: string;
}

const EMPTY: CharacterForm = {
  name: "", role: "", description: "", personality: "", series_id: "", hair_style: "short", expression: "happy",
  skin: "#f2c9a8", hair: "#3b2a24", shirt: "#8b5cf6", pants: "#2b3245", accent: "#22d3ee", hint: "",
};

export default function CharactersPage() {
  return (
    <AppShell>
      <Characters />
    </AppShell>
  );
}

function Characters() {
  const qc = useQueryClient();
  const characters = useQuery({ queryKey: ["characters"], queryFn: () => api.get<Character[]>("/characters") });
  const series = useQuery({ queryKey: ["series"], queryFn: () => api.get<Series[]>("/series") });
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Character | null>(null);
  const [form, setForm] = useState<CharacterForm>(EMPTY);
  const [deleteTarget, setDeleteTarget] = useState<Character | null>(null);
  const [posing, setPosing] = useState<"standing" | "waving" | "happy" | "thinking">("standing");
  const [designing, setDesigning] = useState(false);

  function openCreate() {
    setEditing(null);
    setForm(EMPTY);
    setOpen(true);
  }

  function openEdit(c: Character) {
    setEditing(c);
    setForm({
      name: c.name, role: c.role, description: c.description, personality: c.personality,
      series_id: c.series_id || "", hair_style: c.appearance?.hair_style || "short",
      expression: c.appearance?.expression || "happy",
      skin: c.colors?.skin || "#f2c9a8", hair: c.colors?.hair || "#3b2a24", shirt: c.colors?.shirt || "#8b5cf6",
      pants: c.colors?.pants || "#2b3245", accent: c.colors?.accent || "#22d3ee", hint: "",
    });
    setOpen(true);
  }

  const save = useMutation({
    mutationFn: async () => {
      const appearance = { hair_style: form.hair_style, expression: form.expression };
      const colors = { skin: form.skin, hair: form.hair, shirt: form.shirt, pants: form.pants, accent: form.accent };
      if (editing) {
        return api.patch<Character>(`/characters/${editing.id}`, {
          name: form.name, role: form.role, description: form.description, personality: form.personality,
          appearance, colors, series_id: form.series_id || null,
        });
      }
      return api.post<Character>("/characters", {
        name: form.name, role: form.role, description: form.description, personality: form.personality,
        appearance, colors, series_id: form.series_id || null,
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["characters"] });
      setOpen(false);
      toast.success(editing ? "Character updated" : "Character created", "Poses and expressions were generated.");
    },
    onError: (err) => toast.error("Could not save", err instanceof ApiError ? err.message : String(err)),
  });

  const remove = useMutation({
    mutationFn: (id: string) => api.del(`/characters/${id}`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["characters"] }); toast.success("Character deleted"); },
  });

  async function aiDesign() {
    if (!editing) return;
    setDesigning(true);
    try {
      const updated = await api.post<Character>(`/characters/${editing.id}/ai-design`, { hint: form.hint || form.description });
      qc.invalidateQueries({ queryKey: ["characters"] });
      setEditing(updated);
      setForm((f) => ({ ...f, description: updated.description, personality: updated.personality, hair_style: updated.appearance?.hair_style || f.hair_style, skin: updated.colors?.skin || f.skin, hair: updated.colors?.hair || f.hair, shirt: updated.colors?.shirt || f.shirt, accent: updated.colors?.accent || f.accent }));
      toast.success("AI redesigned the character");
    } catch (err) {
      toast.error("AI design failed", err instanceof ApiError ? err.message : String(err));
    } finally {
      setDesigning(false);
    }
  }

  const previewPose = editing?.poses?.[posing] || "";

  return (
    <>
      <PageHeader title="Character studio" description="Recurring characters keep their look across scenes and episodes." actions={<Button onClick={openCreate}><Plus size={15} /> New character</Button>} />
      {characters.isLoading ? (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{[0, 1, 2, 3].map((i) => <Card key={i} className="h-52 animate-pulse" />)}</div>
      ) : (characters.data || []).length === 0 ? (
        <EmptyState icon={<Users size={18} />} title="No characters yet" description="Create the people who will appear in your stories. Their look stays consistent everywhere." action={<Button size="sm" onClick={openCreate}><Plus size={13} /> Create a character</Button>} />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {characters.data!.map((c) => (
            <Card key={c.id} className="group overflow-hidden transition hover:border-white/15">
              <div className="relative flex h-36 items-end justify-center overflow-hidden border-b border-edge bg-gradient-to-b from-transparent to-accent/[0.06]">
                <div
                  className="h-[132px] w-[66px] [&>svg]:h-full [&>svg]:w-full"
                  dangerouslySetInnerHTML={{ __html: `<svg viewBox="0 0 200 400">${c.poses?.standing || ""}</svg>` }}
                />
                <div className="absolute right-2 top-2 flex gap-1 opacity-0 transition group-hover:opacity-100">
                  <Button variant="secondary" size="icon-sm" onClick={() => openEdit(c)}><Pencil size={11} /></Button>
                  <Button variant="secondary" size="icon-sm" className="text-danger" onClick={() => setDeleteTarget(c)}><Trash2 size={11} /></Button>
                </div>
              </div>
              <CardContent className="p-3.5">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="truncate text-[13px] font-semibold">{c.name}</h3>
                  <Badge variant="muted">{c.poses ? Object.keys(c.poses).length : 0} poses</Badge>
                </div>
                <p className="mt-0.5 truncate text-[11px] text-muted">{c.role || "character"}{c.series_id ? " · series" : ""}</p>
                <div className="mt-2 flex gap-1">
                  {[c.colors?.skin, c.colors?.hair, c.colors?.shirt, c.colors?.accent].filter(Boolean).map((color, i) => (
                    <span key={i} className="h-3 w-3 rounded-full border border-white/10" style={{ background: color }} />
                  ))}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <Dialog open={open} onClose={() => setOpen(false)} title={editing ? `Edit ${editing.name}` : "New character"} description="Every property feeds the SVG generator, so the character stays consistent." size="lg">
        <div className="grid gap-5 md:grid-cols-[1fr_200px]">
          <div className="space-y-3.5">
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Name"><Input autoFocus value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Maya" /></Field>
              <Field label="Role"><Input value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} placeholder="partner, narrator, friend…" /></Field>
            </div>
            <Field label="Description"><Textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="Warm, curious, always carrying a camera…" /></Field>
            <Field label="Personality"><Textarea rows={2} value={form.personality} onChange={(e) => setForm({ ...form, personality: e.target.value })} placeholder="Playful, optimistic, a little chaotic." /></Field>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Series (optional)">
                <Select value={form.series_id} onChange={(e) => setForm({ ...form, series_id: e.target.value })}>
                  <option value="">Standalone</option>
                  {(series.data || []).map((s) => <option key={s.id} value={s.id}>{s.title}</option>)}
                </Select>
              </Field>
              <Field label="Hair style">
                <Select value={form.hair_style} onChange={(e) => setForm({ ...form, hair_style: e.target.value })}>{HAIR_STYLES.map((h) => <option key={h}>{h}</option>)}</Select>
              </Field>
              <Field label="Default expression">
                <Select value={form.expression} onChange={(e) => setForm({ ...form, expression: e.target.value })}>{EXPRESSIONS.map((h) => <option key={h}>{h}</option>)}</Select>
              </Field>
            </div>
            <div>
              <div className="field-label mb-1.5 flex items-center gap-1"><Palette size={10} /> Colors</div>
              <div className="grid grid-cols-5 gap-2">
                {([["skin", "Skin"], ["hair", "Hair"], ["shirt", "Shirt"], ["pants", "Pants"], ["accent", "Accent"]] as const).map(([key, label]) => (
                  <label key={key} className="space-y-1">
                    <span className="block text-[9.5px] text-muted">{label}</span>
                    <input type="color" value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} className="h-7 w-full cursor-pointer rounded-md border border-edge bg-transparent" />
                  </label>
                ))}
              </div>
            </div>
            {editing && (
              <div className="rounded-xl border border-accent/20 bg-accent/[0.04] p-3">
                <div className="mb-1.5 flex items-center gap-1.5 text-[11.5px] font-medium text-accent"><Sparkles size={11} /> AI design</div>
                <div className="flex gap-2">
                  <Input value={form.hint} onChange={(e) => setForm({ ...form, hint: e.target.value })} placeholder="Make them look like a cozy librarian…" />
                  <Button variant="secondary" size="sm" onClick={aiDesign} disabled={designing}>{designing ? "Designing…" : "Design"}</Button>
                </div>
              </div>
            )}
          </div>
          <div className="flex flex-col items-stretch gap-2">
            <div className="flex min-h-[180px] flex-1 items-end justify-center overflow-hidden rounded-xl border border-edge bg-gradient-to-b from-transparent to-accent/[0.07] p-2">
              {previewPose ? (
                <div className="h-[170px] w-[85px] [&>svg]:h-full [&>svg]:w-full" dangerouslySetInnerHTML={{ __html: `<svg viewBox="0 0 200 400">${previewPose}</svg>` }} />
              ) : (
                <div className="flex h-full items-center justify-center text-center text-[10.5px] text-muted">Save the character to generate poses</div>
              )}
            </div>
            <div className="grid grid-cols-4 gap-1">
              {(["standing", "waving", "happy", "thinking"] as const).map((p) => (
                <button key={p} onClick={() => setPosing(p)} className={"rounded-md border px-1 py-1 text-[9.5px] capitalize transition " + (posing === p ? "border-accent/40 bg-accent/10 text-accent" : "border-edge text-muted hover:text-ink")}>{p}</button>
              ))}
            </div>
            <p className="text-center text-[9.5px] leading-relaxed text-muted">Poses regenerate automatically when appearance or colors change.</p>
          </div>
        </div>
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
          <Button onClick={() => save.mutate()} disabled={!form.name.trim() || save.isPending}>
            {save.isPending ? "Saving…" : editing ? "Save changes" : "Create character"}
          </Button>
        </div>
      </Dialog>

      <ConfirmDialog
        open={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && remove.mutate(deleteTarget.id)}
        title={`Delete ${deleteTarget?.name}?`}
        description="Scenes that already use this character keep their SVG, but the character leaves your library."
        confirmLabel="Delete character"
        destructive
      />
    </>
  );
}
