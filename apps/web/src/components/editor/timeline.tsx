"use client";

import { Copy, Plus, Redo2, Scissors, Trash2, Undo2, ZoomIn } from "lucide-react";
import { useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { Scene } from "@/lib/types";
import { useEditor } from "@/stores/editor";
import { toast } from "@/stores/toast";
import { formatDuration, titleCase } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { seekTo } from "@/components/editor/preview";
import { AddSceneDialog } from "@/components/editor/add-scene-dialog";

export function Timeline() {
  const scenes = useEditor((s) => s.scenes);
  const selectedId = useEditor((s) => s.selectedSceneId);
  const zoom = useEditor((s) => s.zoom);
  const historyLen = useEditor((s) => s.history.length);
  const futureLen = useEditor((s) => s.future.length);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [addOpen, setAddOpen] = useState(false);
  const contentRef = useRef<HTMLDivElement>(null);
  const total = scenes.reduce((s, x) => s + x.duration, 0);
  const selected = scenes.find((s) => s.id === selectedId) || null;
  const selectedIndex = scenes.findIndex((s) => s.id === selectedId);

  function onSeek(e: React.MouseEvent) {
    if (!contentRef.current) return;
    const rect = contentRef.current.getBoundingClientRect();
    seekTo((e.clientX - rect.left) / zoom);
  }

  async function duplicate() {
    if (!selected) return;
    try {
      const dup = await api.post<Scene>(`/scenes/${selected.id}/duplicate`);
      useEditor.getState().insertScene(dup, selectedIndex);
      toast.success("Scene duplicated");
    } catch (err) {
      toast.error("Could not duplicate", err instanceof ApiError ? err.message : String(err));
    }
  }

  async function split() {
    const st = useEditor.getState();
    const scene = st.scenes.find((s) => s.id === st.selectedSceneId);
    if (!scene) return;
    const start = st.scenes.slice(0, st.scenes.indexOf(scene)).reduce((a, s) => a + s.duration, 0);
    const local = st.currentTime - start;
    if (local < 0.5 || local > scene.duration - 0.5) {
      toast.error("Move the playhead inside the scene", "The split point must be at least half a second from both edges.");
      return;
    }
    try {
      const [first, second] = await api.post<Scene[]>(`/scenes/${scene.id}/split`, { at_time: local });
      useEditor.setState((s) => ({
        scenes: s.scenes.flatMap((x) => (x.id === scene.id ? [first, second] : [x])),
        selectedSceneId: second.id,
      }));
      toast.success("Scene split");
    } catch (err) {
      toast.error("Could not split the scene", err instanceof ApiError ? err.message : String(err));
    }
  }

  async function remove() {
    if (!selected) return;
    try {
      await api.del(`/scenes/${selected.id}`);
      useEditor.getState().removeSceneLocal(selected.id);
      toast.success("Scene deleted");
    } catch (err) {
      toast.error("Could not delete", err instanceof ApiError ? err.message : String(err));
    }
  }

  return (
    <section className="flex h-[196px] shrink-0 flex-col border-t border-edge bg-panel/30">
      <div className="flex items-center gap-1 border-b border-edge/60 px-3 py-1.5">
        <Button variant="ghost" size="icon-sm" title="Undo (Ctrl+Z)" disabled={!historyLen} onClick={() => useEditor.getState().undo()}>
          <Undo2 size={13} />
        </Button>
        <Button variant="ghost" size="icon-sm" title="Redo (Ctrl+Shift+Z)" disabled={!futureLen} onClick={() => useEditor.getState().redo()}>
          <Redo2 size={13} />
        </Button>
        <div className="mx-1 h-4 w-px bg-edge" />
        <Button variant="ghost" size="icon-sm" title="Add scene" onClick={() => setAddOpen(true)}>
          <Plus size={14} />
        </Button>
        <Button variant="ghost" size="icon-sm" title="Duplicate scene" disabled={!selected} onClick={duplicate}>
          <Copy size={13} />
        </Button>
        <Button variant="ghost" size="icon-sm" title="Split scene at playhead" disabled={!selected} onClick={split}>
          <Scissors size={13} />
        </Button>
        <Button variant="ghost" size="icon-sm" title="Delete scene" disabled={!selected} onClick={() => setConfirmDelete(true)} className="text-danger/80 hover:text-danger">
          <Trash2 size={13} />
        </Button>
        <div className="ml-auto flex items-center gap-2 text-[10.5px] text-muted">
          <ZoomIn size={11} />
          <input
            type="range"
            min={12}
            max={140}
            value={zoom}
            onChange={(e) => useEditor.getState().setZoom(Number(e.target.value))}
            className="w-24"
            aria-label="Timeline zoom"
          />
          <span className="w-10 text-right font-mono">{zoom}px/s</span>
          <span className="hidden items-center gap-1 sm:flex">
            <span className="mx-1 h-3 w-px bg-edge" />
            {scenes.length} scenes · {formatDuration(total)}
          </span>
        </div>
      </div>

      <div className="relative min-h-0 flex-1 overflow-x-auto overflow-y-hidden">
        <div
          ref={contentRef}
          className="relative h-full cursor-crosshair select-none"
          style={{ width: Math.max(800, total * zoom + 80) }}
          onClick={onSeek}
        >
          <Ruler zoom={zoom} total={total} />
          {scenes.map((scene, i) => {
            const start = scenes.slice(0, i).reduce((a, s) => a + s.duration, 0);
            const active = scene.id === selectedId;
            return (
              <div key={scene.id} className="absolute" style={{ left: start * zoom, width: Math.max(40, scene.duration * zoom - 2), top: 32 }}>
                <div
                  draggable
                  onDragStart={(e) => {
                    e.dataTransfer.setData("text/plain", String(i));
                    e.dataTransfer.effectAllowed = "move";
                  }}
                  onDragOver={(e) => {
                    e.preventDefault();
                    e.dataTransfer.dropEffect = "move";
                  }}
                  onDrop={(e) => {
                    e.preventDefault();
                    const from = Number(e.dataTransfer.getData("text/plain"));
                    useEditor.getState().reorderScenes(from, i);
                  }}
                  onClick={(e) => {
                    e.stopPropagation();
                    useEditor.getState().selectScene(scene.id);
                    seekTo(start + 0.001);
                  }}
                  className={
                    "group h-[54px] cursor-grab overflow-hidden rounded-lg border px-2 py-1.5 transition active:cursor-grabbing " +
                    (active ? "border-accent/70 bg-accent/[0.14] shadow-[0_0_0_1px_rgba(167,139,250,0.25)]" : "border-edge bg-white/[0.035] hover:border-white/20 hover:bg-white/[0.06]")
                  }
                  title={`${scene.title} · ${scene.duration.toFixed(1)}s`}
                >
                  <div className="flex items-center gap-1.5 text-[10.5px] font-medium leading-tight">
                    <span className={"h-1.5 w-1.5 shrink-0 rounded-full " + (active ? "bg-accent" : "bg-muted/60")} />
                    <span className="truncate">{scene.title || titleCase(scene.type)}</span>
                  </div>
                  <div className="mt-1 flex items-center justify-between text-[9.5px] text-muted">
                    <span className="truncate">{i + 1} · {titleCase(scene.type)}</span>
                    <span className="shrink-0 font-mono">{scene.duration.toFixed(1)}s</span>
                  </div>
                </div>
              </div>
            );
          })}

          <div className="absolute left-0 right-0 flex items-center gap-1 px-2" style={{ top: 96 }}>
            <span className="w-12 shrink-0 text-[9px] uppercase tracking-wider text-muted">Voice</span>
            <div className="relative h-[18px] flex-1">
              {scenes.map((scene, i) => {
                if (!scene.narration) return null;
                const start = scenes.slice(0, i).reduce((a, s) => a + s.duration, 0);
                return (
                  <div key={scene.id} className="absolute flex h-[18px] items-center overflow-hidden rounded border border-accent-2/20 bg-accent-2/[0.09] px-1.5 text-[9px] text-accent-2/90"
                    style={{ left: start * zoom, width: Math.max(8, scene.duration * zoom - 2) }}>
                    <span className="truncate">{scene.narration}</span>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="absolute left-0 right-0 flex items-center gap-1 px-2" style={{ top: 122 }}>
            <span className="w-12 shrink-0 text-[9px] uppercase tracking-wider text-muted">Music</span>
            <div className="relative h-[18px] flex-1">
              {scenes.map((scene, i) => {
                const start = scenes.slice(0, i).reduce((a, s) => a + s.duration, 0);
                return (
                  <div key={scene.id} className="absolute flex h-[18px] items-center overflow-hidden rounded border border-accent/15 bg-accent/[0.07] px-1.5 text-[9px] text-accent/80"
                    style={{ left: start * zoom, width: Math.max(8, scene.duration * zoom - 2) }}>
                    <span className="truncate capitalize">{scene.mood || "calm"}</span>
                  </div>
                );
              })}
            </div>
          </div>

          <Playhead zoom={zoom} />
        </div>
      </div>

      <ConfirmDialog
        open={confirmDelete}
        onClose={() => setConfirmDelete(false)}
        onConfirm={remove}
        title="Delete this scene?"
        description="The scene and its layers are removed from the project. This cannot be undone."
        confirmLabel="Delete scene"
        destructive
      />
      <AddSceneDialog open={addOpen} onClose={() => setAddOpen(false)} />
    </section>
  );
}

function Ruler({ zoom, total }: { zoom: number; total: number }) {
  const step = zoom >= 70 ? 1 : zoom >= 34 ? 2 : 5;
  const ticks = [];
  for (let t = 0; t <= total + step; t += step) ticks.push(t);
  return (
    <div className="absolute inset-x-0 top-0 h-7 border-b border-edge/50 text-[9px] text-muted/70">
      {ticks.map((t) => (
        <div key={t} className="absolute bottom-0 top-0 border-l border-edge/50 pl-1" style={{ left: t * zoom }}>
          {t % (step * 2) === 0 ? `${t}s` : ""}
        </div>
      ))}
    </div>
  );
}

function Playhead({ zoom }: { zoom: number }) {
  const time = useEditor((s) => s.currentTime);
  return (
    <div className="pointer-events-none absolute bottom-0 top-0 z-20 w-px bg-accent" style={{ left: time * zoom }}>
      <div className="absolute -left-[5px] top-0 h-2.5 w-2.5 rotate-45 rounded-[2px] bg-accent" />
    </div>
  );
}
