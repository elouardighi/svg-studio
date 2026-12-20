"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FolderKanban, Plus, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { Series } from "@/lib/types";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ConfirmDialog, Dialog } from "@/components/ui/dialog";
import { EmptyState, PageHeader } from "@/components/ui/feedback";
import { Field, Input, Textarea } from "@/components/ui/input";
import { timeAgo } from "@/lib/utils";
import { toast } from "@/stores/toast";

const DEFAULT_PALETTE = { bg1: "#1b1035", bg2: "#3d1d63", bg3: "#0e1b3d", ink: "#f6f1ff", accent: "#b18cff", accent2: "#4fe3d0" };

export default function SeriesPage() {
  return (
    <AppShell>
      <SeriesList />
    </AppShell>
  );
}

function SeriesList() {
  const qc = useQueryClient();
  const series = useQuery({ queryKey: ["series"], queryFn: () => api.get<Series[]>("/series") });
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [palette, setPalette] = useState(DEFAULT_PALETTE);
  const [deleteTarget, setDeleteTarget] = useState<Series | null>(null);

  const create = useMutation({
    mutationFn: () => api.post<Series>("/series", { title, description, palette }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["series"] });
      setOpen(false);
      setTitle("");
      setDescription("");
      toast.success("Series created", "Characters and palette are now shared across its episodes.");
    },
    onError: (err) => toast.error("Could not create the series", err instanceof ApiError ? err.message : String(err)),
  });

  const remove = useMutation({
    mutationFn: (id: string) => api.del(`/series/${id}`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["series"] }); toast.success("Series deleted"); },
  });

  return (
    <>
      <PageHeader title="Series manager" description="Multi-episode stories with shared characters, palette and continuity." actions={<Button onClick={() => setOpen(true)}><Plus size={15} /> New series</Button>} />
      {series.isLoading ? (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{[0, 1, 2].map((i) => <Card key={i} className="h-36 animate-pulse" />)}</div>
      ) : (series.data || []).length === 0 ? (
        <EmptyState icon={<FolderKanban size={18} />} title="No series yet" description="A series keeps characters, colors and story rules consistent across episodes." action={<Button size="sm" onClick={() => setOpen(true)}><Plus size={13} /> Start a series</Button>} />
      ) : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {series.data!.map((s) => (
            <Card key={s.id} className="group overflow-hidden transition hover:border-white/15">
              <Link href={`/series/${s.id}`}>
                <div className="h-16 w-full" style={{ background: `linear-gradient(120deg, ${s.palette?.bg1 || "#1b1035"}, ${s.palette?.bg2 || "#3d1d63"} 60%, ${s.palette?.accent || "#b18cff"})` }}>
                  <div className="flex h-full items-end justify-between p-3">
                    <span className="text-[10px] uppercase tracking-[0.18em] text-white/60">Series</span>
                    <span className="flex gap-1">
                      {[s.palette?.accent, s.palette?.accent2, s.palette?.ink].filter(Boolean).map((c, i) => <span key={i} className="h-2.5 w-2.5 rounded-full border border-white/20" style={{ background: c }} />)}
                    </span>
                  </div>
                </div>
              </Link>
              <CardContent className="p-4">
                <div className="flex items-start justify-between gap-2">
                  <Link href={`/series/${s.id}`} className="min-w-0">
                    <h3 className="truncate text-[13.5px] font-semibold hover:text-accent">{s.title}</h3>
                    <p className="mt-0.5 line-clamp-2 text-[11.5px] text-muted">{s.description || "No description yet."}</p>
                  </Link>
                  <Button variant="ghost" size="icon-sm" className="text-danger/60 hover:text-danger" onClick={() => setDeleteTarget(s)}><Trash2 size={12} /></Button>
                </div>
                <div className="mt-2.5 flex items-center gap-1.5">
                  <Badge variant="muted">{timeAgo(s.created_at)}</Badge>
                  {s.summary && <Badge variant="default">has summary</Badge>}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <Dialog open={open} onClose={() => setOpen(false)} title="New series" description="Define the visual identity once; every episode inherits it.">
        <div className="space-y-4">
          <Field label="Title"><Input autoFocus value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Our Story" /></Field>
          <Field label="Description"><Textarea rows={3} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="A multi-episode story about us, told one memory at a time." /></Field>
          <div>
            <div className="field-label mb-1.5">Series palette</div>
            <div className="grid grid-cols-6 gap-2">
              {(Object.keys(DEFAULT_PALETTE) as (keyof typeof DEFAULT_PALETTE)[]).map((key) => (
                <label key={key} className="space-y-1">
                  <span className="block text-[9px] uppercase text-muted">{key}</span>
                  <input type="color" value={palette[key]} onChange={(e) => setPalette({ ...palette, [key]: e.target.value })} className="h-7 w-full cursor-pointer rounded border border-edge bg-transparent" />
                </label>
              ))}
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
            <Button onClick={() => create.mutate()} disabled={!title.trim() || create.isPending}>{create.isPending ? "Creating…" : "Create series"}</Button>
          </div>
        </div>
      </Dialog>

      <ConfirmDialog open={!!deleteTarget} onClose={() => setDeleteTarget(null)} onConfirm={() => deleteTarget && remove.mutate(deleteTarget.id)} title={`Delete "${deleteTarget?.title}"?`} description="Episodes are removed. Projects stay in your library." confirmLabel="Delete series" destructive />
    </>
  );
}
