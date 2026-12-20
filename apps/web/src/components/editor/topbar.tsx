"use client";

import { ArrowLeft, Check, Clapperboard, CloudOff, Download, Loader2, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { downloadText } from "@/lib/utils";
import { useEditor } from "@/stores/editor";
import { toast } from "@/stores/toast";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { RenderDialog } from "@/components/editor/render-dialog";

export function EditorTopbar() {
  const project = useEditor((s) => s.project);
  const saveState = useEditor((s) => s.saveState);
  const dirtyCount = useEditor((s) => s.dirtySceneIds.length);
  const [title, setTitle] = useState(project?.title ?? "");
  const [renderOpen, setRenderOpen] = useState(false);

  useEffect(() => {
    setTitle(project?.title ?? "");
  }, [project?.id, project?.title]);

  async function saveTitle() {
    if (!project) return;
    const cleaned = title.trim();
    if (!cleaned || cleaned === project.title) return;
    try {
      await api.patch(`/projects/${project.id}`, { title: cleaned });
      useEditor.getState().setProjectTitle(cleaned);
    } catch {
      toast.error("Could not rename the project");
      setTitle(project.title);
    }
  }

  async function exportBundle() {
    if (!project) return;
    try {
      const bundle = await api.get<Record<string, unknown>>(`/projects/${project.id}/bundle`);
      downloadText(`${project.title.replace(/[^a-z0-9]+/gi, "-").toLowerCase()}.svgstudio.json`, JSON.stringify(bundle, null, 2), "application/json");
      toast.success("Project bundle exported");
    } catch {
      toast.error("Could not export the project bundle");
    }
  }

  if (!project) return null;

  return (
    <header className="flex h-[52px] shrink-0 items-center gap-3 border-b border-edge bg-panel/60 px-4 backdrop-blur-xl">
      <Link href="/dashboard" className="flex h-8 w-8 items-center justify-center rounded-lg text-muted transition hover:bg-white/5 hover:text-ink" title="Back to dashboard">
        <ArrowLeft size={16} />
      </Link>
      <input
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        onBlur={saveTitle}
        onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()}
        className="w-[220px] truncate rounded-md bg-transparent px-1 py-1 text-[13.5px] font-semibold outline-none transition hover:bg-white/5 focus:bg-white/5"
        aria-label="Project title"
      />
      <Badge variant="muted">{project.aspect}</Badge>
      <Badge variant="muted">{project.width}×{project.height}</Badge>
      <Badge variant="muted">{project.fps} fps</Badge>

      <div className="ml-2 flex items-center gap-1.5 text-[11.5px] text-muted">
        {saveState === "saving" ? (
          <><Loader2 size={12} className="animate-spin" /> Saving…</>
        ) : saveState === "saved" ? (
          <><Check size={12} className="text-success" /> Saved</>
        ) : saveState === "error" ? (
          <><TriangleAlert size={12} className="text-danger" /> Save failed</>
        ) : dirtyCount > 0 ? (
          <><CloudOff size={12} /> {dirtyCount} unsaved</>
        ) : null}
      </div>

      <div className="ml-auto flex items-center gap-2">
        <Button variant="ghost" size="sm" onClick={exportBundle}>
          <Download size={14} /> <span className="hidden sm:inline">Bundle</span>
        </Button>
        <Button size="sm" onClick={() => setRenderOpen(true)}>
          <Clapperboard size={14} /> Render
        </Button>
      </div>
      <RenderDialog open={renderOpen} onClose={() => setRenderOpen(false)} />
    </header>
  );
}
