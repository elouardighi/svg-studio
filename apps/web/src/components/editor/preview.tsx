"use client";

import { ChevronLeft, ChevronRight, Pause, Play, SkipBack, SkipForward } from "lucide-react";
import { useEffect, useRef } from "react";
import { applyFrame, assembleSceneSvg } from "@/lib/scene";
import { formatDuration } from "@/lib/utils";
import { locateScene, totalDuration, useEditor } from "@/stores/editor";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

export function seekTo(time: number) {
  const st = useEditor.getState();
  const total = totalDuration(st.scenes);
  const clamped = Math.max(0, Math.min(Math.max(0, total - 0.001), time));
  st.setCurrentTime(clamped);
  const { scene } = locateScene(st.scenes, clamped);
  if (scene && scene.id !== st.selectedSceneId) st.selectScene(scene.id);
}

export function seekToScene(index: number) {
  const st = useEditor.getState();
  const target = st.scenes[Math.max(0, Math.min(st.scenes.length - 1, index))];
  if (!target) return;
  const start = st.scenes.slice(0, st.scenes.indexOf(target)).reduce((sum, s) => sum + s.duration, 0);
  st.selectScene(target.id);
  seekTo(start + 0.001);
}

export function PreviewStage() {
  const hostRef = useRef<HTMLDivElement>(null);
  const scenes = useEditor((s) => s.scenes);
  const time = useEditor((s) => s.currentTime);
  const selectedId = useEditor((s) => s.selectedSceneId);
  const project = useEditor((s) => s.project);
  const playing = useEditor((s) => s.playing);
  const scene = scenes.find((s) => s.id === selectedId) || null;
  const located = locateScene(scenes, time);
  const local = located.scene?.id === selectedId ? located.local : 0;

  useEffect(() => {
    if (!hostRef.current || !scene) return;
    hostRef.current.innerHTML = assembleSceneSvg(scene.document);
  }, [scene?.id, scene?.document]);

  useEffect(() => {
    if (hostRef.current && scene) applyFrame(hostRef.current, scene.animation?.tracks, local);
  }, [local, scene?.animation, scene?.id]);

  const total = totalDuration(scenes);
  const frame = 1 / (project?.fps || 30);
  const index = scenes.findIndex((s) => s.id === selectedId);

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="flex flex-1 items-center justify-center overflow-hidden p-4 lg:p-6">
        {project && (
          <div
            className="relative max-h-full w-full max-w-[960px] overflow-hidden rounded-xl border border-edge bg-black shadow-panel"
            style={{ aspectRatio: `${project.width} / ${project.height}`, maxWidth: `min(100%, calc((100vh - 330px) * ${project.width / project.height}))` }}
          >
            <div ref={hostRef} className="absolute inset-0 [&>svg]:h-full [&>svg]:w-full" />
            {!scene && (
              <div className="absolute inset-0 flex items-center justify-center text-[13px] text-muted">This project has no scenes yet.</div>
            )}
            <div className="absolute left-2.5 top-2.5 flex items-center gap-1.5">
              <Badge variant="muted" className="bg-black/50 backdrop-blur">{scene?.type.replace(/_/g, " ") || "empty"}</Badge>
              <Badge variant="muted" className="bg-black/50 backdrop-blur">{index + 1} / {scenes.length}</Badge>
            </div>
          </div>
        )}
      </div>

      <div className="flex shrink-0 items-center justify-center gap-1.5 border-t border-edge/60 px-4 py-2">
        <Button variant="ghost" size="icon-sm" title="Previous scene (↑)" onClick={() => seekToScene(index - 1)}>
          <SkipBack size={14} />
        </Button>
        <Button variant="ghost" size="icon-sm" title="Back one frame (←)" onClick={() => seekTo(Math.max(0, time - frame))}>
          <ChevronLeft size={16} />
        </Button>
        <Button size="icon" className="rounded-full" title="Play / pause (space)" onClick={() => useEditor.getState().togglePlaying()}>
          {playing ? <Pause size={16} /> : <Play size={16} className="ml-0.5" />}
        </Button>
        <Button variant="ghost" size="icon-sm" title="Forward one frame (→)" onClick={() => seekTo(Math.min(total, time + frame))}>
          <ChevronRight size={16} />
        </Button>
        <Button variant="ghost" size="icon-sm" title="Next scene (↓)" onClick={() => seekToScene(index + 1)}>
          <SkipForward size={14} />
        </Button>
        <div className="ml-2 min-w-[104px] font-mono text-[11.5px] tabular-nums text-muted">
          {formatDuration(time)} <span className="text-muted/50">/ {formatDuration(total)}</span>
        </div>
        <div className="hidden items-center gap-2 text-[10.5px] text-muted/70 sm:flex">
          <span className="h-3 w-px bg-edge" />
          frame {Math.round(time * (project?.fps || 30))} · {project?.fps || 30} fps
        </div>
      </div>
    </div>
  );
}
