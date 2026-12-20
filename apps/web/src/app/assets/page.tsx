"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, File, Image as ImageIcon, Music, Palette, Plus, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { api, assetUrl, ApiError } from "@/lib/api";
import type { Asset, BrandKit } from "@/lib/types";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { ConfirmDialog, Dialog } from "@/components/ui/dialog";
import { EmptyState, PageHeader } from "@/components/ui/feedback";
import { Field, Input, Select } from "@/components/ui/input";
import { formatBytes, timeAgo } from "@/lib/utils";
import { toast } from "@/stores/toast";

type BrandKitOut = BrandKit;
const DEFAULT_KIT = { bg1: "#1b1035", bg2: "#3d1d63", accent: "#b18cff", accent2: "#4fe3d0" };

function kindIcon(kind: string, mime: string) {
  if (kind === "audio" || mime.startsWith("audio")) return <Music size={15} />;
  if (kind === "image" || mime.startsWith("image")) return <ImageIcon size={15} />;
  if (kind === "font") return <File size={15} />;
  return <File size={15} />;
}

export default function AssetsPage() {
  return (
    <AppShell>
      <Assets />
    </AppShell>
  );
}

function Assets() {
  const qc = useQueryClient();
  const assets = useQuery({ queryKey: ["assets"], queryFn: () => api.get<Asset[]>("/assets") });
  const kits = useQuery({ queryKey: ["brand-kits"], queryFn: () => api.get<BrandKitOut[]>("/brand-kits") });
  const [filter, setFilter] = useState("");
  const [uploading, setUploading] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Asset | null>(null);
  const [kitOpen, setKitOpen] = useState(false);
  const [kitName, setKitName] = useState("");
  const [kitPalette, setKitPalette] = useState(DEFAULT_KIT);
  const fileRef = useRef<HTMLInputElement>(null);

  async function upload(files: FileList) {
    setUploading(true);
    try {
      for (const file of Array.from(files)) {
        const fd = new FormData();
        fd.append("file", file);
        fd.append("kind", file.type.startsWith("audio") ? "audio" : file.type.startsWith("image") ? "image" : "file");
        await api.upload<Asset>("/assets/upload", fd);
      }
      qc.invalidateQueries({ queryKey: ["assets"] });
      toast.success("Upload complete");
    } catch (err) {
      toast.error("Upload failed", err instanceof ApiError ? err.message : String(err));
    } finally {
      setUploading(false);
    }
  }

  const remove = useMutation({
    mutationFn: (id: string) => api.del(`/assets/${id}`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["assets"] }); toast.success("Asset deleted"); },
  });

  const createKit = useMutation({
    mutationFn: () => api.post<BrandKit>("/brand-kits", { name: kitName, palette: kitPalette }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["brand-kits"] }); setKitOpen(false); setKitName(""); toast.success("Brand kit saved"); },
  });

  const filtered = (assets.data || []).filter((a) => !filter || a.kind === filter);

  return (
    <>
      <PageHeader
        title="Asset library"
        description="Images, audio, fonts and documents available to your projects."
        actions={
          <>
            <input ref={fileRef} type="file" multiple className="hidden" onChange={(e) => e.target.files && upload(e.target.files)} />
            <Button onClick={() => fileRef.current?.click()} disabled={uploading}><Upload size={14} /> {uploading ? "Uploading…" : "Upload"}</Button>
          </>
        }
      />

      <div className="mb-4 flex items-center gap-2">
        <Select value={filter} onChange={(e) => setFilter(e.target.value)} className="w-40">
          <option value="">All types</option>
          {["image", "audio", "font", "file"].map((k) => <option key={k} value={k}>{k}</option>)}
        </Select>
        <span className="text-[11.5px] text-muted">{filtered.length} assets</span>
      </div>

      <div className="grid gap-5 xl:grid-cols-[1.7fr_1fr]">
        <div>
          {assets.isLoading ? (
            <div className="grid gap-3 sm:grid-cols-2">{[0, 1, 2, 3].map((i) => <Card key={i} className="h-20 animate-pulse" />)}</div>
          ) : filtered.length === 0 ? (
            <EmptyState icon={<Upload size={18} />} title="No assets" description="Upload images, audio or fonts to use them across your projects." />
          ) : (
            <div className="grid gap-2.5 sm:grid-cols-2">
              {filtered.map((a) => (
                <Card key={a.id} className="group">
                  <CardContent className="flex items-center gap-3 p-3.5">
                    <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-edge bg-white/[0.03] text-accent-2">{kindIcon(a.kind, a.mime)}</div>
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-[12.5px] font-medium">{a.name}</div>
                      <div className="text-[10.5px] text-muted">{formatBytes(a.size_bytes)} · {timeAgo(a.created_at)}</div>
                    </div>
                    <a href={assetUrl(a.id)} download className="rounded-lg p-1.5 text-muted hover:bg-white/5 hover:text-ink" title="Download"><Download size={13} /></a>
                    <button className="rounded-lg p-1.5 text-danger/60 hover:bg-danger/10 hover:text-danger" onClick={() => setDeleteTarget(a)} title="Delete"><Trash2 size={13} /></button>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </div>

        <div>
          <Card>
            <CardHeader className="flex-row items-center justify-between">
              <h3 className="flex items-center gap-2 text-[13px] font-semibold"><Palette size={14} className="text-accent" /> Brand kits</h3>
              <Button variant="ghost" size="icon-sm" onClick={() => setKitOpen(true)}><Plus size={13} /></Button>
            </CardHeader>
            <CardContent className="space-y-2">
              {(kits.data || []).length === 0 && <p className="text-[12px] leading-relaxed text-muted">Save a palette and fonts once, reuse them across projects and series.</p>}
              {(kits.data || []).map((kit) => (
                <div key={kit.id} className="flex items-center gap-2 rounded-lg border border-edge p-2">
                  <div className="flex flex-1 gap-1">
                    {Object.values(kit.palette || {}).slice(0, 5).map((c, i) => <span key={i} className="h-4 w-4 rounded-full border border-white/10" style={{ background: c }} />)}
                  </div>
                  <span className="text-[12px]">{kit.name}</span>
                  <Badge variant="muted">{Object.keys(kit.palette || {}).length} colors</Badge>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>

      <ConfirmDialog open={!!deleteTarget} onClose={() => setDeleteTarget(null)} onConfirm={() => deleteTarget && remove.mutate(deleteTarget.id)} title={`Delete ${deleteTarget?.name}?`} description="The file is removed from storage. Scenes referencing it keep their embedded SVG." confirmLabel="Delete asset" destructive />

      <Dialog open={kitOpen} onClose={() => setKitOpen(false)} title="New brand kit">
        <div className="space-y-3">
          <Field label="Name"><Input value={kitName} onChange={(e) => setKitName(e.target.value)} placeholder="Terra brand" /></Field>
          <div className="grid grid-cols-4 gap-2">
            {Object.entries(kitPalette).map(([key, value]) => (
              <label key={key} className="space-y-1">
                <span className="block text-[9px] uppercase text-muted">{key}</span>
                <input type="color" value={value} onChange={(e) => setKitPalette({ ...kitPalette, [key]: e.target.value })} className="h-7 w-full cursor-pointer rounded border border-edge bg-transparent" />
              </label>
            ))}
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setKitOpen(false)}>Cancel</Button>
            <Button onClick={() => createKit.mutate()} disabled={!kitName.trim()}>Save kit</Button>
          </div>
        </div>
      </Dialog>
    </>
  );
}
