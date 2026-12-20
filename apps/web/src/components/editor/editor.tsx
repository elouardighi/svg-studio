"use client";

import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, ArrowLeft } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef } from "react";
import { api, ApiError } from "@/lib/api";
import type { ProjectDetail, Scene } from "@/lib/types";
import { locateScene, totalDuration, useEditor } from "@/stores/editor";
import { toast } from "@/stores/toast";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/feedback";
import { EditorTopbar } from "@/components/editor/topbar";
import { LeftPanel } from "@/components/editor/left-panel";
import { PreviewStage } from "@/components/editor/preview";
import { Timeline } from "@/components/editor/timeline";
import { Inspector } from "@/components/editor/inspector";

export function Editor({ projectId }: { projectId: string }) {
  const hydratedFor = useRef<string | null>(null);
  const projectQuery = useQuery({ queryKey: ["project", projectId], queryFn: () => api.get<ProjectDetail>(`/projects/${projectId}`) });
  const scenesQuery = useQuery({ queryKey: ["scenes", projectId], queryFn: () => api.get<Scene[]>(`/projects/${projectId}/scenes`) });

  useEffect(() => {
    if (hydratedFor.current === projectId) return;
    if (projectQuery.data && scenesQuery.data) {
      useEditor.getState().hydrate(projectQuery.data, scenesQuery.data);
      hydratedFor.current = projectId;
    }
  }, [projectId, projectQuery.data, scenesQuery.data]);

  useEffect(() => () => useEditor.getState().reset(), []);

  useAutosave();
  useReorderSync(projectId);
  usePlayback();
  useKeyboardShortcuts();

  if (projectQuery.isLoading || scenesQuery.isLoading) {
    return (
      <div className="flex h-screen items-center justify-center gap-3 text-sm text-muted">
        <Spinner /> Loading project…
      </div>
    );
  }
  if (projectQuery.error || scenesQuery.error) {
    const err = projectQuery.error || scenesQuery.error;
    return (
      <div className="flex h-screen flex-col items-center justify-center gap-3 px-6 text-center">
        <AlertTriangle className="text-warning" size={22} />
        <div className="text-sm text-muted">{err instanceof ApiError ? err.message : "Could not load this project."}</div>
        <Link href="/dashboard"><Button variant="secondary"><ArrowLeft size={14} /> Back to dashboard</Button></Link>
      </div>
    );
  }

  return (
    <div className="flex h-screen flex-col overflow-hidden">
      <EditorTopbar />
      <div className="flex min-h-0 flex-1">
        <LeftPanel />
        <div className="flex min-w-0 flex-1 flex-col">
          <PreviewStage />
          <Timeline />
        </div>
        <Inspector />
      </div>
    </div>
  );
}

/** Debounced autosave of edited scenes, plus server-side save indicator. */
function useAutosave() {
  const dirty = useEditor((s) => s.dirtySceneIds);
  const scenes = useEditor((s) => s.scenes);

  useEffect(() => {
    if (!dirty.length) return;
    const timer = setTimeout(async () => {
      useEditor.getState().setSaveState("saving");
      const saved: string[] = [];
      try {
        for (const id of dirty) {
          const scene = useEditor.getState().scenes.find((s) => s.id === id);
          if (!scene) continue;
          await api.patch(`/scenes/${id}`, {
            type: scene.type,
            title: scene.title,
            duration: scene.duration,
            narration: scene.narration,
            on_screen_text: scene.on_screen_text,
            mood: scene.mood,
            visual_description: scene.visual_description,
            document: scene.document,
            animation: scene.animation,
            transition: scene.transition,
          });
          saved.push(id);
        }
        useEditor.getState().markSaved(saved);
      } catch (err) {
        useEditor.getState().setSaveState("error");
        toast.error("Autosave failed", err instanceof ApiError ? err.message : String(err));
      }
    }, 850);
    return () => clearTimeout(timer);
  }, [dirty, scenes]);
}

function useReorderSync(projectId: string) {
  const pending = useEditor((s) => s.pendingReorder);
  const scenes = useEditor((s) => s.scenes);
  useEffect(() => {
    if (!pending) return;
    const timer = setTimeout(async () => {
      try {
        await api.put(`/scenes/by-project/${projectId}/reorder`, { scene_ids: scenes.map((s) => s.id) });
        useEditor.getState().setPendingReorder(false);
      } catch (err) {
        toast.error("Could not save the new scene order", err instanceof ApiError ? err.message : String(err));
      }
    }, 500);
    return () => clearTimeout(timer);
  }, [pending, scenes, projectId]);
}

/** Master clock. Updates the store at 30 Hz and moves selection across scenes. */
function usePlayback() {
  const playing = useEditor((s) => s.playing);
  useEffect(() => {
    if (!playing) return;
    let raf = 0;
    let last = performance.now();
    let lastPush = 0;
    const tick = (now: number) => {
      const dt = (now - last) / 1000;
      last = now;
      const st = useEditor.getState();
      const total = totalDuration(st.scenes);
      let t = st.currentTime + dt;
      if (t >= total) t = 0;
      if (now - lastPush > 33) {
        lastPush = now;
        st.setCurrentTime(t);
        const { scene } = locateScene(st.scenes, t);
        if (scene && scene.id !== st.selectedSceneId) st.selectScene(scene.id);
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing]);
}

function useKeyboardShortcuts() {
  const seek = useCallback((t: number) => {
    const st = useEditor.getState();
    const total = totalDuration(st.scenes);
    const clamped = Math.max(0, Math.min(Math.max(0, total - 0.001), t));
    st.setCurrentTime(clamped);
    const { scene } = locateScene(st.scenes, clamped);
    if (scene && scene.id !== st.selectedSceneId) st.selectScene(scene.id);
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && (["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName) || target.isContentEditable)) return;
      const st = useEditor.getState();
      const frame = 1 / (st.project?.fps || 30);
      if (e.code === "Space") {
        e.preventDefault();
        st.togglePlaying();
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        st.setPlaying(false);
        seek(st.currentTime + frame * (e.shiftKey ? 10 : 1));
      } else if (e.key === "ArrowLeft") {
        e.preventDefault();
        st.setPlaying(false);
        seek(st.currentTime - frame * (e.shiftKey ? 10 : 1));
      } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        const { index } = locateScene(st.scenes, st.currentTime);
        const next = e.key === "ArrowDown" ? index + 1 : index - 1;
        const target = st.scenes[Math.max(0, Math.min(st.scenes.length - 1, next))];
        if (target) seek(totalDuration(st.scenes.slice(0, st.scenes.indexOf(target))));
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
        e.preventDefault();
        if (e.shiftKey) st.redo();
        else st.undo();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "y") {
        e.preventDefault();
        st.redo();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [seek]);
}
