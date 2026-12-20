"use client";

import { useQuery } from "@tanstack/react-query";
import { Loader2, Plus } from "lucide-react";
import { useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { Scene, TemplateInfo } from "@/lib/types";
import { useEditor } from "@/stores/editor";
import { toast } from "@/stores/toast";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/input";
import { titleCase } from "@/lib/utils";

export function AddSceneDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const project = useEditor((s) => s.project);
  const templates = useQuery({ queryKey: ["scene-templates"], queryFn: () => api.get<TemplateInfo[]>("/templates/scenes") });
  const [type, setType] = useState("text_card");
  const [title, setTitle] = useState("");
  const [duration, setDuration] = useState("6");
  const [narration, setNarration] = useState("");
  const [onScreen, setOnScreen] = useState("");
  const [busy, setBusy] = useState(false);

  async function create() {
    if (!project) return;
    setBusy(true);
    try {
      const scene = await api.post<Scene>(`/scenes/by-project/${project.id}`, {
        type,
        title: title || titleCase(type),
        duration: Math.max(0.5, Number(duration) || 6),
        narration,
        on_screen_text: onScreen || title,
        mood: "calm",
      });
      useEditor.getState().insertScene(scene, useEditor.getState().scenes.length - 1);
      toast.success("Scene added");
      onClose();
      setTitle("");
      setNarration("");
      setOnScreen("");
    } catch (err) {
      toast.error("Could not add the scene", err instanceof ApiError ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open={open} onClose={onClose} title="Add a scene" description="Start from a layout and fill in your content.">
      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-3">
          <Field label="Scene type">
            <Select value={type} onChange={(e) => setType(e.target.value)}>
              {(templates.data || []).map((t) => <option key={t.type} value={t.type}>{t.label}</option>)}
            </Select>
          </Field>
          <Field label="Duration (seconds)">
            <Input type="number" min={0.5} step={0.5} value={duration} onChange={(e) => setDuration(e.target.value)} />
          </Field>
        </div>
        <Field label="Title">
          <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="A short heading" />
        </Field>
        <Field label="Narration">
          <Textarea rows={2} value={narration} onChange={(e) => setNarration(e.target.value)} placeholder="What the voice-over says…" />
        </Field>
        <Field label="On-screen text">
          <Input value={onScreen} onChange={(e) => setOnScreen(e.target.value)} placeholder="Text displayed in the scene" />
        </Field>
        <div className="flex justify-end gap-2 pt-1">
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button onClick={create} disabled={busy}>
            {busy ? <Loader2 size={14} className="animate-spin" /> : <Plus size={14} />} Add scene
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
