"use client";

import { useQuery } from "@tanstack/react-query";
import { Layers, Loader2, MoveRight, Plus, Sparkles, Trash2, Volume2, Wand2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, API_URL, ApiError } from "@/lib/api";
import type { Keyframe, Scene, TemplateInfo, Track } from "@/lib/types";
import { locateScene, useEditor } from "@/stores/editor";
import { useAuthStore } from "@/stores/auth";
import { toast } from "@/stores/toast";
import { titleCase } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/input";
import { Slider } from "@/components/ui/controls";
import { Tabs } from "@/components/ui/tabs";

const MOODS = ["love", "hope", "nostalgia", "happy", "sad", "tension", "action", "dark", "calm", "dreamy", "cinematic", "mystery"];
const EASINGS = ["easeOut", "easeInOut", "easeIn", "linear", "easeOutBack", "easeOutQuint", "spring"];

export function Inspector() {
  const tab = useEditor((s) => s.inspectorTab);
  const setTab = useEditor((s) => s.setInspectorTab);
  return (
    <aside className="hidden w-[310px] shrink-0 flex-col border-l border-edge bg-panel/30 xl:flex">
      <div className="p-2">
        <Tabs
          compact
          value={tab}
          onChange={setTab}
          tabs={[
            { value: "scene", label: "Scene" },
            { value: "layers", label: "Layers" },
            { value: "motion", label: "Motion" },
          ]}
        />
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto p-3">
        {tab === "scene" && <ScenePanel />}
        {tab === "layers" && <LayersPanel />}
        {tab === "motion" && <MotionPanel />}
      </div>
    </aside>
  );
}

function useSelectedScene(): Scene | null {
  const scenes = useEditor((s) => s.scenes);
  const selectedId = useEditor((s) => s.selectedSceneId);
  return scenes.find((s) => s.id === selectedId) || null;
}

export function useLocalTime(scene: Scene | null): number {
  const scenes = useEditor((s) => s.scenes);
  const time = useEditor((s) => s.currentTime);
  if (!scene) return 0;
  const located = locateScene(scenes, time);
  return located.scene?.id === scene.id ? located.local : 0;
}

function ScenePanel() {
  const scene = useSelectedScene();
  const project = useEditor((s) => s.project);
  const localTime = useLocalTime(scene);
  const templates = useQuery({ queryKey: ["scene-templates"], queryFn: () => api.get<TemplateInfo[]>("/templates/scenes") });
  const [dataJson, setDataJson] = useState("{}");
  const [rebuildBusy, setRebuildBusy] = useState(false);
  const [regenOpen, setRegenOpen] = useState(false);
  const [regenInstructions, setRegenInstructions] = useState("");
  const [accentOpen, setAccentOpen] = useState(false);
  const [accentPrompt, setAccentPrompt] = useState("");
  const [actionBusy, setActionBusy] = useState(false);
  const [audioBusy, setAudioBusy] = useState(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const planScene = (scene?.generation_meta as { plan_scene?: Record<string, unknown> } | undefined)?.plan_scene;
  useEffect(() => {
    if (!scene) return;
    const data = (planScene?.data as Record<string, unknown>) || {};
    setDataJson(JSON.stringify(data, null, 2));
  }, [scene?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!scene || !project) {
    return <p className="px-1 pt-2 text-[12px] text-muted">Select a scene to edit it.</p>;
  }

  function patch(patch: Partial<Scene>, recordHistory = true) {
    useEditor.getState().updateScene(scene!.id, patch, recordHistory);
  }

  async function previewNarration() {
    setAudioBusy(true);
    try {
      const token = useAuthStore.getState().token;
      const res = await fetch(`${API_URL}/api/v1/scenes/${scene!.id}/narration-preview`, {
        method: "POST",
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!res.ok) {
        const data = (await res.json().catch(() => ({}))) as { detail?: string };
        throw new Error(data.detail || `HTTP ${res.status}`);
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      audioRef.current?.pause();
      const audio = new Audio(url);
      audioRef.current = audio;
      audio.onended = () => URL.revokeObjectURL(url);
      await audio.play();
    } catch (err) {
      toast.error("Narration preview failed", err instanceof Error ? err.message : String(err));
    } finally {
      setAudioBusy(false);
    }
  }

  async function rebuild() {
    let parsed: Record<string, unknown> = {};
    try {
      parsed = JSON.parse(dataJson || "{}");
    } catch {
      toast.error("Data is not valid JSON");
      return;
    }
    setRebuildBusy(true);
    try {
      const updated = await api.post<Scene>(`/scenes/${scene!.id}/rebuild`, {
        type: scene!.type,
        title: scene!.title,
        narration: scene!.narration,
        on_screen_text: scene!.on_screen_text,
        mood: scene!.mood,
        visual_description: scene!.visual_description,
        data: parsed,
      });
      useEditor.getState().replaceScene(updated);
      toast.success("Scene visuals rebuilt");
    } catch (err) {
      toast.error("Could not rebuild", err instanceof ApiError ? err.message : String(err));
    } finally {
      setRebuildBusy(false);
    }
  }

  async function regenerate() {
    setActionBusy(true);
    try {
      const updated = await api.post<Scene>(`/scenes/${scene!.id}/regenerate`, {
        instructions: regenInstructions,
        keep_duration: true,
      });
      useEditor.getState().replaceScene(updated);
      setRegenOpen(false);
      toast.success("Scene regenerated by AI");
    } catch (err) {
      toast.error("Regeneration failed", err instanceof ApiError ? err.message : String(err));
    } finally {
      setActionBusy(false);
    }
  }

  async function accent() {
    setActionBusy(true);
    try {
      const updated = await api.post<Scene>(`/scenes/${scene!.id}/ai-accent`, { prompt: accentPrompt });
      useEditor.getState().replaceScene(updated);
      setAccentOpen(false);
      toast.success("AI accent added as a layer");
    } catch (err) {
      toast.error("Accent generation failed", err instanceof ApiError ? err.message : String(err));
    } finally {
      setActionBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-2.5">
        <Field label="Type">
          <Select value={scene.type} onChange={(e) => patch({ type: e.target.value })}>
            {(templates.data || []).map((t) => <option key={t.type} value={t.type}>{t.label}</option>)}
          </Select>
        </Field>
        <Field label="Duration (s)">
          <Input
            type="number" min={0.5} step={0.5} value={scene.duration}
            onChange={(e) => patch({ duration: Math.max(0.5, Number(e.target.value) || 0.5) }, false)}
          />
        </Field>
      </div>
      <Field label="Title">
        <Input value={scene.title} onChange={(e) => patch({ title: e.target.value }, false)} />
      </Field>
      <Field label="On-screen text">
        <Textarea rows={2} value={scene.on_screen_text} onChange={(e) => patch({ on_screen_text: e.target.value }, false)} />
      </Field>
      <div className="space-y-1.5">
        <div className="flex items-center justify-between">
          <span className="field-label">Narration (voice-over)</span>
          <button
            type="button"
            onClick={previewNarration}
            disabled={audioBusy || !scene.narration.trim()}
            className="flex items-center gap-1 text-[10.5px] text-accent transition hover:underline disabled:opacity-40"
            title="Synthesize and play this narration"
          >
            {audioBusy ? <Loader2 size={10} className="animate-spin" /> : <Volume2 size={10} />} Preview
          </button>
        </div>
        <Textarea rows={3} value={scene.narration} onChange={(e) => patch({ narration: e.target.value }, false)} />
      </div>
      <div className="grid grid-cols-2 gap-2.5">
        <Field label="Mood">
          <Select value={scene.mood} onChange={(e) => patch({ mood: e.target.value })}>
            {MOODS.map((m) => <option key={m} value={m}>{titleCase(m)}</option>)}
          </Select>
        </Field>
        <Field label="Transition">
          <Select value={scene.transition?.type || "fade"} onChange={(e) => patch({ transition: { ...scene.transition, type: e.target.value } })}>
            {["fade", "cut"].map((t) => <option key={t}>{t}</option>)}
          </Select>
        </Field>
      </div>
      <Field label="Visual description">
        <Textarea rows={2} value={scene.visual_description} onChange={(e) => patch({ visual_description: e.target.value }, false)} />
      </Field>

      <details className="rounded-xl border border-edge bg-white/[0.02] p-3">
        <summary className="cursor-pointer text-[11.5px] font-medium text-muted">Advanced · template data (JSON)</summary>
        <textarea
          value={dataJson}
          onChange={(e) => setDataJson(e.target.value)}
          rows={7}
          spellCheck={false}
          className="mt-2 w-full resize-y rounded-lg border border-edge bg-black/30 p-2 font-mono text-[10.5px] leading-relaxed outline-none focus:border-accent/40"
        />
        <p className="mt-1 text-[10.5px] leading-relaxed text-muted">
          The data used by this layout: bullets, chart values, events, dialogue lines, character poses…
        </p>
      </details>

      <Button className="w-full" onClick={rebuild} disabled={rebuildBusy} variant="secondary">
        {rebuildBusy ? <Loader2 size={13} className="animate-spin" /> : <Wand2 size={13} />} Rebuild visuals from fields
      </Button>
      <div className="grid grid-cols-2 gap-2">
        <Button variant="outline" size="sm" onClick={() => setRegenOpen(true)}>
          <Sparkles size={12} /> Redo with AI
        </Button>
        <Button variant="outline" size="sm" onClick={() => setAccentOpen(true)}>
          <Plus size={12} /> AI accent
        </Button>
      </div>

      <div className="rounded-lg border border-edge bg-white/[0.02] p-2.5 text-[10.5px] leading-relaxed text-muted">
        Playhead in scene: <span className="font-mono text-ink">{localTime.toFixed(2)}s</span> / {scene.duration.toFixed(2)}s · id {scene.id.slice(0, 8)}
      </div>

      <Dialog open={regenOpen} onClose={() => setRegenOpen(false)} title="Regenerate this scene with AI" description="The model rewrites the scene content; the SVG engine redraws it.">
        <div className="space-y-3">
          <Field label="Instructions">
            <Textarea rows={3} value={regenInstructions} onChange={(e) => setRegenInstructions(e.target.value)} placeholder="Make it warmer, shorter, mention the rainy evening…" />
          </Field>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setRegenOpen(false)}>Cancel</Button>
            <Button onClick={regenerate} disabled={actionBusy}>
              {actionBusy ? <Loader2 size={13} className="animate-spin" /> : <Sparkles size={13} />} Regenerate
            </Button>
          </div>
        </div>
      </Dialog>

      <Dialog open={accentOpen} onClose={() => setAccentOpen(false)} title="Add an AI vector accent" description="The model draws a decorative SVG fragment from your palette. It is sanitized before entering the scene.">
        <div className="space-y-3">
          <Field label="What should it look like?">
            <Textarea rows={2} value={accentPrompt} onChange={(e) => setAccentPrompt(e.target.value)} placeholder="Soft floating petals in the corners, subtle…" />
          </Field>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setAccentOpen(false)}>Cancel</Button>
            <Button onClick={accent} disabled={actionBusy}>
              {actionBusy ? <Loader2 size={13} className="animate-spin" /> : <Plus size={13} />} Generate accent
            </Button>
          </div>
        </div>
      </Dialog>
    </div>
  );
}

function LayersPanel() {
  const scene = useSelectedScene();
  const selectedLayerId = useEditor((s) => s.selectedLayerId);
  if (!scene) return <p className="px-1 pt-2 text-[12px] text-muted">Select a scene first.</p>;
  const layers = scene.document?.layers || [];
  const layer = layers.find((l) => l.id === selectedLayerId);
  return (
    <div className="space-y-3">
      <div className="space-y-1">
        {[...layers].reverse().map((l) => (
          <button
            key={l.id}
            onClick={() => useEditor.getState().selectLayer(l.id)}
            className={
              "flex w-full items-center gap-2 rounded-lg border px-2 py-1.5 text-left text-[11.5px] transition " +
              (l.id === selectedLayerId ? "border-accent/40 bg-accent/[0.08]" : "border-transparent hover:border-edge hover:bg-white/[0.03]")
            }
          >
            <Layers size={11} className="shrink-0 text-muted" />
            <span className="min-w-0 flex-1 truncate">{l.name}</span>
            <Badge variant="muted" className="px-1.5 py-0 text-[9px]">{l.type}</Badge>
          </button>
        ))}
      </div>
      {layer ? (
        <div className="space-y-3 rounded-xl border border-edge bg-white/[0.02] p-3">
          <div className="flex items-center justify-between">
            <span className="text-[12px] font-medium">{layer.name}</span>
            <Badge variant="default">{layer.type}</Badge>
          </div>
          <Field label={`Opacity · ${Math.round((layer.opacity ?? 1) * 100)}%`}>
            <Slider value={(layer.opacity ?? 1) * 100} min={0} max={100} onChange={(v) => useEditor.getState().updateLayer(scene.id, layer.id, { opacity: v / 100 })} />
          </Field>
          <div className="grid grid-cols-2 gap-2">
            <Field label="Origin X">
              <Input type="number" value={Math.round(layer.origin?.[0] ?? 0)} onChange={(e) => useEditor.getState().updateLayer(scene.id, layer.id, { origin: [Number(e.target.value), layer.origin?.[1] ?? 0] })} />
            </Field>
            <Field label="Origin Y">
              <Input type="number" value={Math.round(layer.origin?.[1] ?? 0)} onChange={(e) => useEditor.getState().updateLayer(scene.id, layer.id, { origin: [layer.origin?.[0] ?? 0, Number(e.target.value)] })} />
            </Field>
          </div>
          <div className="flex items-center gap-2 text-[11.5px]">
            <label className="flex items-center gap-1.5">
              <input type="checkbox" checked={!!layer.hidden} onChange={(e) => useEditor.getState().updateLayer(scene.id, layer.id, { hidden: e.target.checked })} className="accent-[#a78bfa]" /> Hidden
            </label>
            <label className="ml-auto flex items-center gap-1.5">
              <input type="checkbox" checked={!!layer.locked} onChange={(e) => useEditor.getState().updateLayer(scene.id, layer.id, { locked: e.target.checked })} className="accent-[#a78bfa]" /> Locked
            </label>
          </div>
          <div className="flex gap-1.5">
            <Button variant="secondary" size="sm" className="flex-1" onClick={() => useEditor.getState().moveLayer(scene.id, layer.id, 1)}>Up</Button>
            <Button variant="secondary" size="sm" className="flex-1" onClick={() => useEditor.getState().moveLayer(scene.id, layer.id, -1)}>Down</Button>
            <Button variant="destructive" size="icon-sm" onClick={() => useEditor.getState().deleteLayer(scene.id, layer.id)}><Trash2 size={12} /></Button>
          </div>
        </div>
      ) : (
        <p className="px-1 text-[11.5px] leading-relaxed text-muted">Select a layer to change its opacity, stacking order or visibility.</p>
      )}
    </div>
  );
}

function MotionPanel() {
  const scene = useSelectedScene();
  const selectedLayerId = useEditor((s) => s.selectedLayerId);
  const localTime = useLocalTime(scene);
  if (!scene) return <p className="px-1 pt-2 text-[12px] text-muted">Select a scene first.</p>;
  const tracks = scene.animation?.tracks || [];
  const layerTracks = selectedLayerId ? tracks.filter((t) => t.target === selectedLayerId) : [];
  const layer = (scene.document?.layers || []).find((l) => l.id === selectedLayerId);

  function saveTracks(next: Track[]) {
    useEditor.getState().updateTracks(scene!.id, next);
  }

  function addPreset(preset: string) {
    if (!selectedLayerId || !scene) return;
    const t = Math.max(0, Math.round(localTime * 10) / 10);
    const presets: Record<string, Track> = {
      "Fade in": { target: selectedLayerId, property: "opacity", keyframes: [{ t, value: 0, easing: "easeOut" }, { t: t + 0.8, value: 1, easing: "easeOut" }] },
      "Fade out": { target: selectedLayerId, property: "opacity", keyframes: [{ t, value: 1, easing: "easeInOut" }, { t: t + 0.6, value: 0, easing: "easeInOut" }] },
      "Slide up": { target: selectedLayerId, property: "translate", keyframes: [{ t, value: [0, 60], easing: "easeOutQuint" }, { t: t + 0.8, value: [0, 0], easing: "easeOutQuint" }] },
      "Slide right": { target: selectedLayerId, property: "translate", keyframes: [{ t, value: [-80, 0], easing: "easeOutQuint" }, { t: t + 0.8, value: [0, 0], easing: "easeOutQuint" }] },
      "Scale in": { target: selectedLayerId, property: "scale", keyframes: [{ t, value: 0.6, easing: "easeOutBack" }, { t: t + 0.7, value: 1, easing: "easeOutBack" }] },
      "Draw on": { target: selectedLayerId, property: "draw", keyframes: [{ t, value: 0, easing: "easeInOut" }, { t: t + 1, value: 1, easing: "easeInOut" }] },
    };
    const presetTrack = presets[preset];
    const existing = tracks.findIndex((tr) => tr.target === presetTrack.target && tr.property === presetTrack.property);
    const next = [...tracks];
    if (existing >= 0) next[existing] = presetTrack;
    else next.push(presetTrack);
    saveTracks(next);
    toast.success(`${preset} animation added`);
  }

  function updateKeyframe(trackIndex: number, kfIndex: number, patch: Partial<Keyframe>) {
    const next = tracks.map((tr, i) =>
      i === trackIndex ? { ...tr, keyframes: tr.keyframes.map((kf, j) => (j === kfIndex ? { ...kf, ...patch } : kf)) } : tr
    ) as Track[];
    saveTracks(next);
  }

  function deleteTrack(trackIndex: number) {
    saveTracks(tracks.filter((_, i) => i !== trackIndex));
  }

  return (
    <div className="space-y-3">
      {!selectedLayerId || !layer ? (
        <p className="px-1 text-[11.5px] leading-relaxed text-muted">Select a layer in the Layers tab to edit its animation.</p>
      ) : (
        <>
          <div className="flex items-center justify-between">
            <span className="text-[12px] font-medium">{layer.name}</span>
            <span className="text-[10.5px] text-muted">{layerTracks.length} tracks</span>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {["Fade in", "Fade out", "Slide up", "Slide right", "Scale in", "Draw on"].map((p) => (
              <button key={p} onClick={() => addPreset(p)} className="rounded-full border border-edge bg-white/[0.03] px-2 py-1 text-[10.5px] text-muted transition hover:border-accent/40 hover:text-ink">
                + {p}
              </button>
            ))}
          </div>
          <div className="space-y-2">
            {layerTracks.length === 0 && <p className="text-[11px] text-muted">No animation on this layer yet. Add a preset above or a keyframe below.</p>}
            {layerTracks.map((track) => {
              const trackIndex = tracks.indexOf(track);
              return (
                <div key={`${track.target}-${track.property}`} className="rounded-xl border border-edge bg-white/[0.02] p-2.5">
                  <div className="mb-2 flex items-center justify-between">
                    <Badge variant="cyan" className="capitalize">{track.property}</Badge>
                    <button onClick={() => deleteTrack(trackIndex)} className="text-muted hover:text-danger"><Trash2 size={11} /></button>
                  </div>
                  <div className="space-y-1.5">
                    {track.keyframes.map((kf, j) => (
                      <div key={j} className="flex items-center gap-1.5 text-[10.5px]">
                        <MoveRight size={10} className="text-muted" />
                        <input
                          type="number" step={0.1} value={kf.t}
                          onChange={(e) => updateKeyframe(trackIndex, j, { t: Number(e.target.value) })}
                          className="w-12 rounded border border-edge bg-black/20 px-1 py-0.5 font-mono outline-none focus:border-accent/40"
                          title="Time (s)"
                        />
                        {Array.isArray(kf.value) ? (
                          <>
                            <input type="number" value={Number((kf.value as number[])[0])} onChange={(e) => updateKeyframe(trackIndex, j, { value: [Number(e.target.value), Number((kf.value as number[])[1])] })} className="w-12 rounded border border-edge bg-black/20 px-1 py-0.5 font-mono outline-none focus:border-accent/40" />
                            <input type="number" value={Number((kf.value as number[])[1])} onChange={(e) => updateKeyframe(trackIndex, j, { value: [Number((kf.value as number[])[0]), Number(e.target.value)] })} className="w-12 rounded border border-edge bg-black/20 px-1 py-0.5 font-mono outline-none focus:border-accent/40" />
                          </>
                        ) : (
                          <input
                            type="number" step={0.05} value={Number(kf.value)}
                            onChange={(e) => updateKeyframe(trackIndex, j, { value: Number(e.target.value) })}
                            className="w-14 rounded border border-edge bg-black/20 px-1 py-0.5 font-mono outline-none focus:border-accent/40"
                          />
                        )}
                        <select
                          value={kf.easing || "easeOut"}
                          onChange={(e) => updateKeyframe(trackIndex, j, { easing: e.target.value })}
                          className="ml-auto min-w-0 flex-1 rounded border border-edge bg-black/20 px-1 py-0.5 text-[10px] outline-none"
                        >
                          {EASINGS.map((e) => <option key={e}>{e}</option>)}
                        </select>
                      </div>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        </>
      )}
    </div>
  );
}
