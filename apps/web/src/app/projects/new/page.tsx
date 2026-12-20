"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Film, Loader2, Sparkles, Wand2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { Memory, ProjectDetail, Series, StoryResult } from "@/lib/types";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Field, Input, Select, Textarea } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/feedback";
import { SegmentedControl } from "@/components/ui/tabs";
import { Slider } from "@/components/ui/controls";
import { cn, titleCase } from "@/lib/utils";
import { toast } from "@/stores/toast";

const STORY_TYPES = [
  "personal_story", "romance", "birthday", "documentary", "travel", "educational",
  "advertisement", "presentation", "social", "fiction", "data_story", "motivational", "cinematic",
];

const EXAMPLE_BRIEFS = [
  "Create a beautiful animated series about my relationship, starting from the day we met.",
  "A 45 second explainer about how photosynthesis works, for high school students.",
  "A warm birthday video for my mom's 60th, with her garden and our family dog.",
  "An ad for a ceramic coffee mug brand called Terra, calm and premium.",
];

export default function NewProjectPage() {
  return (
    <AppShell>
      <NewProject />
    </AppShell>
  );
}

function NewProject() {
  const router = useRouter();
  const stylesQuery = useQuery({ queryKey: ["styles"], queryFn: () => api.get<Record<string, Record<string, string>>>("/templates/styles") });
  const memoriesQuery = useQuery({ queryKey: ["memories"], queryFn: () => api.get<Memory[]>("/memories") });
  const seriesQuery = useQuery({ queryKey: ["series"], queryFn: () => api.get<Series[]>("/series") });

  const [brief, setBrief] = useState("");
  const [title, setTitle] = useState("");
  const [storyType, setStoryType] = useState("personal_story");
  const [style, setStyle] = useState("dreamy");
  const [aspect, setAspect] = useState("16:9");
  const [duration, setDuration] = useState(60);
  const [memoryIds, setMemoryIds] = useState<string[]>([]);
  const [seriesId, setSeriesId] = useState("");
  const [consentCloud, setConsentCloud] = useState(true);
  const [busy, setBusy] = useState<"" | "blank" | "generate">("");
  const [stage, setStage] = useState("");

  const styles = stylesQuery.data || {};

  async function createProject(withGeneration: boolean) {
    if (!brief.trim() && withGeneration) {
      toast.error("Tell the story first", "Write a few words about what the video should be.");
      return;
    }
    setBusy(withGeneration ? "generate" : "blank");
    try {
      setStage("Creating project…");
      const project = await api.post<ProjectDetail>("/projects", {
        title: title.trim() || (brief.trim().slice(0, 60) || "Untitled project"),
        description: brief.slice(0, 400),
        story_type: storyType,
        style,
        aspect,
        fps: 30,
        brief,
        series_id: seriesId || null,
        allow_cloud_ai: consentCloud,
      });
      if (withGeneration) {
        setStage("Writing the story plan and drawing scenes…");
        const result = await api.post<StoryResult>(`/projects/${project.id}/generate`, {
          brief,
          story_type: storyType,
          style,
          aspect,
          duration,
          memory_ids: memoryIds,
          series_id: seriesId || null,
          consent_cloud: consentCloud,
          project_id: project.id,
        });
        if (result.warnings?.length) toast.info("Story created with notes", result.warnings[0]);
        else toast.success("Story ready", `${result.engine === "ai" ? "AI" : "Template engine"} planned your scenes.`);
      }
      router.push(`/projects/${project.id}`);
    } catch (err) {
      toast.error("Could not create the project", err instanceof ApiError ? err.message : String(err));
    } finally {
      setBusy("");
      setStage("");
    }
  }

  return (
    <>
      <PageHeader title="New project" description="Describe the story. SVG Studio plans it, writes it, draws it and sets it in motion." />
      <div className="grid gap-6 xl:grid-cols-[1.5fr_1fr]">
        <Card>
          <CardContent className="space-y-5 p-6">
            <Field label="What should this video be about?" hint="Be specific: people, places, feelings, the moment you want to remember.">
              <Textarea
                autoFocus
                rows={5}
                value={brief}
                onChange={(e) => setBrief(e.target.value)}
                placeholder="Create a beautiful animated series about my relationship, starting from the day we met at a coffee shop in Lisbon…"
              />
            </Field>
            <div className="flex flex-wrap gap-1.5">
              {EXAMPLE_BRIEFS.map((example, i) => (
                <button
                  key={i}
                  onClick={() => setBrief(example)}
                  className="rounded-full border border-edge bg-white/[0.03] px-2.5 py-1 text-[11px] text-muted transition hover:border-accent/30 hover:text-ink"
                >
                  {example.slice(0, 52)}…
                </button>
              ))}
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Title (optional)">
                <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Auto-generated from the brief" />
              </Field>
              <Field label="Story type">
                <Select value={storyType} onChange={(e) => setStoryType(e.target.value)}>
                  {STORY_TYPES.map((t) => <option key={t} value={t}>{titleCase(t)}</option>)}
                </Select>
              </Field>
            </div>

            <Field label="Visual style">
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                {Object.entries(styles).map(([key, pal]) => (
                  <button
                    key={key}
                    onClick={() => setStyle(key)}
                    className={cn(
                      "group overflow-hidden rounded-xl border p-2 text-left transition",
                      style === key ? "border-accent/60 bg-accent/[0.08]" : "border-edge bg-white/[0.02] hover:border-white/20"
                    )}
                  >
                    <div className="mb-2 flex h-10 items-end gap-1 overflow-hidden rounded-lg p-1.5" style={{ background: `linear-gradient(135deg, ${pal.bg1}, ${pal.bg2})` }}>
                      <span className="h-2 w-2 rounded-full" style={{ background: pal.accent }} />
                      <span className="h-3 w-1.5 rounded-full" style={{ background: pal.accent2 }} />
                      <span className="h-1.5 flex-1 rounded-full" style={{ background: pal.ink, opacity: 0.4 }} />
                    </div>
                    <div className="text-[11.5px] font-medium capitalize">{key}</div>
                  </button>
                ))}
              </div>
            </Field>

            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Aspect ratio">
                <SegmentedControl
                  className="w-full"
                  value={aspect}
                  onChange={setAspect}
                  options={[
                    { value: "16:9", label: "16:9" },
                    { value: "9:16", label: "9:16" },
                    { value: "1:1", label: "1:1" },
                    { value: "4:5", label: "4:5" },
                  ]}
                />
              </Field>
              <Field label={`Target duration · ${duration}s`}>
                <Slider value={duration} onChange={setDuration} min={15} max={300} step={5} className="mt-3" />
              </Field>
            </div>

            {(memoriesQuery.data?.length || 0) > 0 && (
              <Field label="Use memories (private)" hint="Selected memories are only sent to cloud AI when you allow it.">
                <div className="flex max-h-32 flex-wrap gap-1.5 overflow-y-auto rounded-xl border border-edge p-2">
                  {memoriesQuery.data!.map((m) => {
                    const selected = memoryIds.includes(m.id);
                    return (
                      <button
                        key={m.id}
                        onClick={() => setMemoryIds((ids) => (selected ? ids.filter((x) => x !== m.id) : [...ids, m.id]))}
                        className={cn(
                          "rounded-full border px-2.5 py-1 text-[11px] transition",
                          selected ? "border-accent/50 bg-accent/15 text-accent" : "border-edge bg-white/[0.02] text-muted hover:text-ink"
                        )}
                      >
                        {m.title}
                      </button>
                    );
                  })}
                </div>
              </Field>
            )}

            {(seriesQuery.data?.length || 0) > 0 && (
              <Field label="Part of a series (keeps characters and identity consistent)">
                <Select value={seriesId} onChange={(e) => setSeriesId(e.target.value)}>
                  <option value="">Standalone project</option>
                  {seriesQuery.data!.map((s) => <option key={s.id} value={s.id}>{s.title}</option>)}
                </Select>
              </Field>
            )}

            <label className="flex items-start gap-2.5 rounded-xl border border-edge bg-white/[0.02] p-3">
              <input type="checkbox" checked={consentCloud} onChange={(e) => setConsentCloud(e.target.checked)} className="mt-0.5 accent-[#a78bfa]" />
              <span className="text-[12px] leading-relaxed text-muted">
                Allow cloud AI providers for this project. When unchecked, only local models are used and private memories are never sent anywhere.
              </span>
            </label>

            <div className="flex flex-wrap items-center gap-2 pt-1">
              <Button size="lg" onClick={() => createProject(true)} disabled={!!busy || !brief.trim()}>
                {busy === "generate" ? <Loader2 size={16} className="animate-spin" /> : <Wand2 size={16} />}
                {busy === "generate" ? "Generating…" : "Generate story"}
              </Button>
              <Button size="lg" variant="secondary" onClick={() => createProject(false)} disabled={!!busy}>
                {busy === "blank" ? <Loader2 size={16} className="animate-spin" /> : <Film size={15} />} Blank project
              </Button>
              {stage && <span className="text-[12px] text-muted">{stage}</span>}
            </div>
          </CardContent>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardContent className="space-y-3 p-5">
              <div className="flex items-center gap-2 text-[13px] font-semibold"><Sparkles size={15} className="text-accent" /> What happens next</div>
              {[
                ["Understanding", "The AI reads your brief, audience and tone."],
                ["Story plan", "Scenes, narration, moods and visual direction as structured JSON."],
                ["Drawing", "Original vector scenes from the SVG engine, consistent characters."],
                ["Editing", "Every layer, animation and word stays editable in the timeline."],
                ["Rendering", "Local frame rendering plus narration and music to MP4."],
              ].map(([title, desc], i) => (
                <div key={title} className="flex gap-3">
                  <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full border border-edge bg-white/[0.03] text-[10.5px] text-accent">{i + 1}</div>
                  <div>
                    <div className="text-[12.5px] font-medium">{title}</div>
                    <div className="text-[11.5px] leading-relaxed text-muted">{desc}</div>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-5">
              <div className="mb-2 text-[12px] font-medium">Output</div>
              <div className="flex flex-wrap gap-1.5">
                {["MP4 · H.264", "WebM", "GIF", "PNG sequence", "SRT subtitles", "Script TXT", "Asset pack"].map((f) => <Badge key={f} variant="muted">{f}</Badge>)}
              </div>
              <p className="mt-3 text-[11.5px] leading-relaxed text-muted">
                Generation uses your configured provider for this task. Without one, a deterministic template engine structures your brief instead - you can always add AI later.
              </p>
            </CardContent>
          </Card>
        </div>
      </div>
    </>
  );
}
