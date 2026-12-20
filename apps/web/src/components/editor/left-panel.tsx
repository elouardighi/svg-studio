"use client";

import { useQuery } from "@tanstack/react-query";
import {
  ArrowDown,
  ArrowUp,
  Download,
  Eye,
  EyeOff,
  Film,
  Layers,
  Lock,
  Plus,
  Trash2,
  Unlock,
  UserPlus,
} from "lucide-react";
import { useState } from "react";
import { api, assetUrl } from "@/lib/api";
import type { Asset, Character } from "@/lib/types";
import { useEditor } from "@/stores/editor";
import { toast } from "@/stores/toast";
import { formatBytes, titleCase } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/feedback";
import { Tabs } from "@/components/ui/tabs";
import { seekTo } from "@/components/editor/preview";
import { AddSceneDialog } from "@/components/editor/add-scene-dialog";

export function LeftPanel() {
  const tab = useEditor((s) => s.leftTab);
  const setTab = useEditor((s) => s.setLeftTab);
  return (
    <aside className="flex w-[232px] shrink-0 flex-col border-r border-edge bg-panel/30">
      <div className="p-2">
        <Tabs
          compact
          value={tab}
          onChange={setTab}
          tabs={[
            { value: "scenes", label: "Scenes", icon: <Film size={11} /> },
            { value: "layers", label: "Layers", icon: <Layers size={11} /> },
            { value: "library", label: "Library", icon: <UserPlus size={11} /> },
          ]}
        />
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
        {tab === "scenes" && <SceneList />}
        {tab === "layers" && <LayerList />}
        {tab === "library" && <LibraryPanel />}
      </div>
    </aside>
  );
}

function SceneList() {
  const scenes = useEditor((s) => s.scenes);
  const selectedId = useEditor((s) => s.selectedSceneId);
  const project = useEditor((s) => s.project);
  const [addOpen, setAddOpen] = useState(false);
  const palette = project?.palette || {};
  let acc = 0;
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between px-1 pb-1 pt-1.5">
        <span className="text-[10.5px] font-medium uppercase tracking-wider text-muted">{scenes.length} scenes</span>
        <Button variant="ghost" size="icon-sm" title="Add scene" onClick={() => setAddOpen(true)}>
          <Plus size={13} />
        </Button>
      </div>
      {scenes.map((scene, i) => {
        const start = acc;
        acc += scene.duration;
        const active = scene.id === selectedId;
        return (
          <button
            key={scene.id}
            onClick={() => {
              useEditor.getState().selectScene(scene.id);
              seekTo(start + 0.001);
            }}
            className={
              "group flex w-full items-center gap-2 rounded-lg border px-1.5 py-1.5 text-left transition " +
              (active ? "border-accent/40 bg-accent/[0.08]" : "border-transparent hover:border-edge hover:bg-white/[0.03]")
            }
          >
            <div
              className="flex h-8 w-11 shrink-0 items-center justify-center overflow-hidden rounded-md border border-white/5"
              style={{ background: `linear-gradient(135deg, ${palette.bg1 || "#1b1035"}, ${palette.bg2 || "#3d1d63"})` }}
            >
              <span className="text-[8.5px] font-semibold uppercase tracking-wider text-white/70">{scene.type.slice(0, 4)}</span>
            </div>
            <div className="min-w-0 flex-1">
              <div className="truncate text-[11.5px] font-medium leading-tight">{scene.title || titleCase(scene.type)}</div>
              <div className="mt-0.5 flex items-center gap-1.5 text-[10px] text-muted">
                <span>{i + 1}</span>·<span>{scene.duration.toFixed(1)}s</span>
              </div>
            </div>
          </button>
        );
      })}
      <AddSceneDialog open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  );
}

function LayerList() {
  const scenes = useEditor((s) => s.scenes);
  const selectedId = useEditor((s) => s.selectedSceneId);
  const selectedLayerId = useEditor((s) => s.selectedLayerId);
  const scene = scenes.find((s) => s.id === selectedId);
  const layers = [...(scene?.document?.layers || [])].reverse();
  if (!scene) return <EmptyState title="No scene selected" description="Pick a scene to see its layers." className="mt-2 py-8" />;
  return (
    <div className="space-y-0.5 pt-1.5">
      {layers.map((layer) => {
        const active = layer.id === selectedLayerId;
        return (
          <div
            key={layer.id}
            className={
              "group flex items-center gap-1 rounded-lg px-1.5 py-1 text-[11.5px] transition " +
              (active ? "bg-accent/[0.1] text-ink" : "text-muted hover:bg-white/[0.03] hover:text-ink")
            }
          >
            <button
              className="flex h-5 w-5 items-center justify-center rounded hover:bg-white/10"
              title={layer.hidden ? "Show layer" : "Hide layer"}
              onClick={() => useEditor.getState().updateLayer(scene.id, layer.id, { hidden: !layer.hidden })}
            >
              {layer.hidden ? <EyeOff size={11} /> : <Eye size={11} />}
            </button>
            <button
              className="flex h-5 w-5 items-center justify-center rounded hover:bg-white/10"
              title={layer.locked ? "Unlock layer" : "Lock layer"}
              onClick={() => useEditor.getState().updateLayer(scene.id, layer.id, { locked: !layer.locked })}
            >
              {layer.locked ? <Lock size={10} /> : <Unlock size={10} className="opacity-40" />}
            </button>
            <button className="min-w-0 flex-1 truncate text-left" onClick={() => useEditor.getState().selectLayer(layer.id)}>
              {layer.name}
            </button>
            {active && (
              <span className="flex items-center">
                <button className="rounded p-0.5 hover:bg-white/10" title="Move up" onClick={() => useEditor.getState().moveLayer(scene.id, layer.id, 1)}>
                  <ArrowUp size={11} />
                </button>
                <button className="rounded p-0.5 hover:bg-white/10" title="Move down" onClick={() => useEditor.getState().moveLayer(scene.id, layer.id, -1)}>
                  <ArrowDown size={11} />
                </button>
                <button className="rounded p-0.5 text-danger hover:bg-danger/10" title="Delete layer" onClick={() => useEditor.getState().deleteLayer(scene.id, layer.id)}>
                  <Trash2 size={11} />
                </button>
              </span>
            )}
          </div>
        );
      })}
    </div>
  );
}

function LibraryPanel() {
  const scenes = useEditor((s) => s.scenes);
  const selectedId = useEditor((s) => s.selectedSceneId);
  const characters = useQuery({ queryKey: ["characters"], queryFn: () => api.get<Character[]>("/characters") });
  const assets = useQuery({ queryKey: ["assets"], queryFn: () => api.get<Asset[]>("/assets") });

  function insertCharacter(c: Character) {
    const st = useEditor.getState();
    const scene = st.scenes.find((s) => s.id === st.selectedSceneId);
    if (!scene) {
      toast.info("Select a scene first");
      return;
    }
    const layerId = `char-${c.id.slice(0, 6)}-${Date.now().toString(36).slice(-4)}`;
    const svg = c.poses?.standing || "";
    const doc = {
      ...scene.document,
      layers: [
        ...(scene.document.layers || []),
        { id: layerId, name: c.name, type: "character", svg, opacity: 1, origin: [scene.document.width * 0.5, scene.document.height * 0.9] as [number, number], hidden: false, locked: false },
      ],
    };
    const tracks = [
      ...(scene.animation?.tracks || []),
      { target: layerId, property: "opacity", keyframes: [{ t: 0, value: 0, easing: "easeOut" }, { t: 0.8, value: 1, easing: "easeOut" }] },
      { target: layerId, property: "translate", keyframes: [{ t: 0, value: [0, 40], easing: "easeOut" }, { t: 0.9, value: [0, 0], easing: "easeOut" }] },
    ];
    st.updateScene(scene.id, { document: doc, animation: { tracks } });
    st.selectLayer(layerId);
    toast.success(`${c.name} added to the scene`);
  }

  return (
    <div className="space-y-4 pt-2">
      <div>
        <div className="mb-1.5 px-1 text-[10.5px] font-medium uppercase tracking-wider text-muted">Characters</div>
        {characters.data?.length ? (
          <div className="space-y-1">
            {characters.data.map((c) => (
              <div key={c.id} className="flex items-center gap-2 rounded-lg border border-edge bg-white/[0.02] p-1.5">
                <div className="flex h-8 w-8 items-center justify-center overflow-hidden rounded-md bg-accent/10" dangerouslySetInnerHTML={{ __html: miniCharacter(c) }} />
                <div className="min-w-0 flex-1">
                  <div className="truncate text-[11.5px] font-medium">{c.name}</div>
                  <div className="truncate text-[10px] text-muted">{c.role || "character"}</div>
                </div>
                <Button variant="ghost" size="icon-sm" title="Insert into scene" onClick={() => insertCharacter(c)} disabled={!selectedId}>
                  <Plus size={12} />
                </Button>
              </div>
            ))}
          </div>
        ) : (
          <p className="px-1 text-[11.5px] leading-relaxed text-muted">No characters yet. Create them in the Character studio.</p>
        )}
      </div>
      <div>
        <div className="mb-1.5 px-1 text-[10.5px] font-medium uppercase tracking-wider text-muted">Assets</div>
        {assets.data?.length ? (
          <div className="space-y-1">
            {assets.data.slice(0, 30).map((a) => (
              <div key={a.id} className="flex items-center gap-2 rounded-lg px-1 py-1 text-[11px] hover:bg-white/[0.03]">
                <Badge variant="muted" className="shrink-0 px-1.5 py-0 text-[9px] uppercase">{a.kind}</Badge>
                <span className="min-w-0 flex-1 truncate">{a.name}</span>
                <span className="text-[9.5px] text-muted">{formatBytes(a.size_bytes)}</span>
                <a href={assetUrl(a.id)} download className="text-muted hover:text-ink" title="Download">
                  <Download size={11} />
                </a>
              </div>
            ))}
          </div>
        ) : (
          <p className="px-1 text-[11.5px] leading-relaxed text-muted">Upload images, audio and fonts on the Assets page.</p>
        )}
      </div>
    </div>
  );
}

function miniCharacter(c: Character): string {
  const inner = c.poses?.standing || "";
  return `<svg viewBox="0 0 200 400" style="height:32px;width:16px">${inner}</svg>`;
}
