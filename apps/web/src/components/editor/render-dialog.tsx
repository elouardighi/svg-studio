"use client";

import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Clapperboard, Download, ExternalLink, Loader2, XCircle } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { api, ApiError, fileUrl } from "@/lib/api";
import type { Capabilities, RenderJob } from "@/lib/types";
import { useEditor } from "@/stores/editor";
import { toast } from "@/stores/toast";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Select } from "@/components/ui/input";
import { Switch, Progress } from "@/components/ui/controls";
import { SegmentedControl } from "@/components/ui/tabs";
import { formatBytes, formatDuration } from "@/lib/utils";

const FORMATS = [
  { value: "mp4", label: "MP4 · H.264" },
  { value: "webm", label: "WebM · VP9" },
  { value: "gif", label: "GIF" },
  { value: "png_sequence", label: "PNG frames" },
];

export function RenderDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const project = useEditor((s) => s.project);
  const scenes = useEditor((s) => s.scenes);
  const [format, setFormat] = useState("mp4");
  const [scale, setScale] = useState("1");
  const [fps, setFps] = useState(String(project?.fps || 30));
  const [narration, setNarration] = useState(true);
  const [music, setMusic] = useState(true);
  const [burn, setBurn] = useState(false);
  const [mood, setMood] = useState("");
  const [voice, setVoice] = useState("");
  const [starting, setStarting] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);

  const capabilities = useQuery({ queryKey: ["capabilities"], queryFn: () => api.get<Capabilities>("/templates/capabilities") });
  const moods = useQuery({ queryKey: ["moods"], queryFn: () => api.get<string[]>("/templates/moods") });
  const voices = useQuery({ queryKey: ["voices"], queryFn: () => api.get<{ id: string; name: string; provider: string }[]>("/templates/voices") });
  const job = useQuery({
    queryKey: ["render", jobId],
    queryFn: () => api.get<RenderJob>(`/renders/${jobId}`),
    enabled: !!jobId,
    refetchInterval: (query) => {
      const data = query.state.data;
      return data && ["completed", "failed", "cancelled", "interrupted"].includes(data.status) ? false : 1200;
    },
  });

  if (!project) return null;
  const width = Math.max(64, Math.round((project.width * Number(scale)) / 2) * 2);
  const height = Math.max(64, Math.round((project.height * Number(scale)) / 2) * 2);
  const caps = capabilities.data;
  const renderReady = !!caps?.rasterizer?.ok && !!caps?.ffmpeg;
  const current = job.data;
  const running = current && !["completed", "failed", "cancelled", "interrupted"].includes(current.status);

  async function start() {
    setStarting(true);
    try {
      const res = await api.post<RenderJob>(`/renders?project_id=${project!.id}`, {
        format,
        width,
        height,
        fps: Number(fps),
        include_narration: narration,
        include_music: music,
        burn_subtitles: burn,
        music_mood: mood || null,
        voice,
      });
      setJobId(res.id);
      toast.success("Render started", "Frames are rendered locally in the background.");
    } catch (err) {
      toast.error("Could not start the render", err instanceof ApiError ? err.message : String(err));
    } finally {
      setStarting(false);
    }
  }

  return (
    <Dialog open={open} onClose={onClose} title="Render video" description="Frames are rasterized locally and encoded with ffmpeg.">
      {!renderReady && (
        <div className="mb-4 rounded-xl border border-warning/25 bg-warning/[0.07] p-3 text-[12px] leading-relaxed text-warning">
          Rendering is unavailable: {!caps?.ffmpeg ? "ffmpeg is not installed. " : ""}
          {!caps?.rasterizer?.ok ? caps?.rasterizer?.error || "the SVG rasterizer is not available. Run npm install in packages/renderer." : ""}
        </div>
      )}
      {!current ? (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <Field label="Format">
              <Select value={format} onChange={(e) => setFormat(e.target.value)}>
                {FORMATS.map((f) => <option key={f.value} value={f.value}>{f.label}</option>)}
              </Select>
            </Field>
            <Field label="Resolution">
              <Select value={scale} onChange={(e) => setScale(e.target.value)}>
                <option value="1">{project.width}×{project.height} (project)</option>
                <option value="0.75">{Math.round(project.width * 0.75)}×{Math.round(project.height * 0.75)}</option>
                <option value="0.5">{Math.round(project.width * 0.5)}×{Math.round(project.height * 0.5)} (fast)</option>
              </Select>
            </Field>
            <Field label="Frame rate">
              <Select value={fps} onChange={(e) => setFps(e.target.value)}>
                {Array.from(new Set([String(project.fps), "12", "24", "30", "60"]))
                  .sort((a, b) => Number(a) - Number(b))
                  .map((f) => <option key={f} value={f}>{f} fps{f === String(project.fps) ? " (project)" : ""}</option>)}
              </Select>
            </Field>
            <Field label="Music mood (optional override)">
              <Select value={mood} onChange={(e) => setMood(e.target.value)}>
                <option value="">Follow each scene</option>
                {(moods.data || []).map((m) => <option key={m} value={m}>{m}</option>)}
              </Select>
            </Field>
            <Field label="Narration voice">
              <Select value={voice} onChange={(e) => setVoice(e.target.value)}>
                <option value="">Provider default</option>
                {(voices.data || []).map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}
              </Select>
            </Field>
          </div>
          <div className="space-y-2.5 rounded-xl border border-edge p-3.5">
            <ToggleRow label="Narration (text to speech)" checked={narration} onChange={setNarration} />
            <ToggleRow label="Background music (procedural)" checked={music} onChange={setMusic} />
            <ToggleRow label="Burn subtitles into the video" checked={burn} onChange={setBurn} />
          </div>
          <div className="flex items-center justify-between text-[12px] text-muted">
            <span>{scenes.length} scenes · {formatDuration(scenes.reduce((s, x) => s + x.duration, 0))} timeline</span>
            <span>{width}×{height} @ {fps} fps</span>
          </div>
          <Button className="w-full" size="lg" onClick={start} disabled={!renderReady || starting || !scenes.length}>
            {starting ? <Loader2 size={16} className="animate-spin" /> : <Clapperboard size={16} />} Start render
          </Button>
        </div>
      ) : (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <Badge
              variant={current.status === "completed" ? "success" : current.status === "failed" ? "danger" : "cyan"}
              className="capitalize"
            >
              {current.status}
            </Badge>
            <span className="text-[12px] text-muted">{current.stage}</span>
          </div>
          <Progress value={current.progress} tone={current.status === "failed" ? "danger" : current.status === "completed" ? "success" : "accent"} />
          <div className="flex justify-between text-[11.5px] text-muted">
            <span>{current.progress.toFixed(0)}%</span>
            <span>{current.duration ? formatDuration(current.duration) : ""}</span>
          </div>
          {current.error && (
            <div className="flex items-start gap-2 rounded-lg border border-danger/25 bg-danger/[0.06] p-3 text-[12px] text-danger">
              <XCircle size={14} className="mt-0.5 shrink-0" /> {current.error}
            </div>
          )}
          {current.status === "completed" && (
            <div className="space-y-3 rounded-xl border border-success/25 bg-success/[0.05] p-4">
              <div className="flex items-center gap-2 text-[13px] font-medium text-success">
                <CheckCircle2 size={15} /> Render complete
              </div>
              <div className="text-[12px] text-muted">
                {formatBytes(current.output_size)} · {current.format.toUpperCase()} · {current.width}×{current.height}
              </div>
              <div className="flex gap-2">
                <a href={fileUrl(current.output_path)} download>
                  <Button size="sm"><Download size={13} /> Download</Button>
                </a>
                <Link href="/renders" onClick={onClose}>
                  <Button size="sm" variant="secondary"><ExternalLink size={13} /> Open render manager</Button>
                </Link>
              </div>
            </div>
          )}
          {running && <p className="text-[11.5px] text-muted">You can close this dialog; the render keeps running in the background.</p>}
          {!running && current.status !== "completed" && (
            <Button variant="secondary" className="w-full" onClick={() => setJobId(null)}>Try different settings</Button>
          )}
        </div>
      )}
    </Dialog>
  );
}

function ToggleRow({ label, checked, onChange }: { label: string; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <div className="flex items-center justify-between gap-4">
      <span className="text-[12.5px]">{label}</span>
      <Switch checked={checked} onChange={onChange} />
    </div>
  );
}
