"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Clapperboard, ExternalLink, Plus, Save, Trash2 } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { Character, Episode, ProjectDetail, Series } from "@/lib/types";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ConfirmDialog, Dialog } from "@/components/ui/dialog";
import { Field, Input, Textarea } from "@/components/ui/input";
import { PageHeader, Spinner } from "@/components/ui/feedback";
import { toast } from "@/stores/toast";

export default function SeriesDetailPage() {
  return (
    <AppShell>
      <SeriesDetail />
    </AppShell>
  );
}

function SeriesDetail() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const qc = useQueryClient();
  const seriesQuery = useQuery({ queryKey: ["series", params.id], queryFn: () => api.get<Series>(`/series/${params.id}`) });
  const episodesQuery = useQuery({ queryKey: ["episodes", params.id], queryFn: () => api.get<Episode[]>(`/series/${params.id}/episodes`) });
  const charactersQuery = useQuery({ queryKey: ["characters", "series", params.id], queryFn: () => api.get<Character[]>(`/characters?series_id=${params.id}`) });

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [summary, setSummary] = useState("");
  const [rules, setRules] = useState("{}");
  const [palette, setPalette] = useState<Record<string, string>>({});
  const [epOpen, setEpOpen] = useState(false);
  const [epTitle, setEpTitle] = useState("");
  const [epSummary, setEpSummary] = useState("");
  const [epNumber, setEpNumber] = useState(1);
  const [deleteEpisode, setDeleteEpisode] = useState<Episode | null>(null);
  const [creatingProject, setCreatingProject] = useState<string | null>(null);

  useEffect(() => {
    const s = seriesQuery.data;
    if (!s) return;
    setTitle(s.title);
    setDescription(s.description);
    setSummary(s.summary);
    setRules(JSON.stringify(s.continuity_rules || {}, null, 2));
    setPalette(s.palette || {});
  }, [seriesQuery.data]);

  const save = useMutation({
    mutationFn: () => {
      let parsedRules: Record<string, unknown> = {};
      try {
        parsedRules = JSON.parse(rules || "{}");
      } catch {
        throw new Error("Continuity rules must be valid JSON");
      }
      return api.patch<Series>(`/series/${params.id}`, { title, description, summary, palette, continuity_rules: parsedRules });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["series"] });
      toast.success("Series saved");
    },
    onError: (err) => toast.error("Could not save", err instanceof ApiError ? err.message : String(err)),
  });

  const createEpisode = useMutation({
    mutationFn: () => api.post<Episode>(`/series/${params.id}/episodes`, { title: epTitle, summary: epSummary, number: epNumber }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["episodes", params.id] });
      setEpOpen(false);
      setEpTitle("");
      setEpSummary("");
      toast.success("Episode added");
    },
    onError: (err) => toast.error("Could not add episode", err instanceof ApiError ? err.message : String(err)),
  });

  const removeEpisode = useMutation({
    mutationFn: (id: string) => api.del(`/episodes/${id}`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["episodes", params.id] }); toast.success("Episode removed"); },
  });

  async function createProjectFor(ep: Episode) {
    setCreatingProject(ep.id);
    try {
      const project = await api.post<ProjectDetail>("/projects", {
        title: ep.title,
        description: ep.summary,
        story_type: "personal_story",
        style: "dreamy",
        aspect: "16:9",
        series_id: params.id,
        brief: ep.summary || ep.title,
      });
      await api.patch(`/episodes/${ep.id}`, { project_id: project.id });
      qc.invalidateQueries({ queryKey: ["episodes", params.id] });
      router.push(`/projects/${project.id}`);
    } catch (err) {
      toast.error("Could not create the episode project", err instanceof ApiError ? err.message : String(err));
    } finally {
      setCreatingProject(null);
    }
  }

  if (seriesQuery.isLoading) return <div className="flex h-64 items-center justify-center"><Spinner /></div>;
  if (!seriesQuery.data) return <p className="text-sm text-muted">Series not found.</p>;
  const series = seriesQuery.data;

  return (
    <>
      <PageHeader
        breadcrumb={<Link href="/series" className="inline-flex items-center gap-1 hover:text-ink"><ArrowLeft size={11} /> All series</Link>}
        title={series.title}
        description={series.description || "A multi-episode story."}
        actions={<Button onClick={() => save.mutate()} disabled={save.isPending}><Save size={14} /> {save.isPending ? "Saving…" : "Save changes"}</Button>}
      />

      <div className="grid gap-5 xl:grid-cols-[1.6fr_1fr]">
        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle>Identity</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <Field label="Title"><Input value={title} onChange={(e) => setTitle(e.target.value)} /></Field>
              <Field label="Description"><Textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} /></Field>
              <Field label="Series summary (fed to every new episode for continuity)"><Textarea rows={3} value={summary} onChange={(e) => setSummary(e.target.value)} placeholder="Episode 1: we met in Lisbon. Episode 2: the first trip…" /></Field>
              <div>
                <div className="field-label mb-1.5">Palette</div>
                <div className="grid grid-cols-6 gap-2">
                  {Object.entries(palette).map(([key, value]) => (
                    <label key={key} className="space-y-1">
                      <span className="block text-[9px] uppercase text-muted">{key}</span>
                      <input type="color" value={value} onChange={(e) => setPalette({ ...palette, [key]: e.target.value })} className="h-7 w-full cursor-pointer rounded border border-edge bg-transparent" />
                    </label>
                  ))}
                </div>
              </div>
              <Field label="Continuity rules (JSON)" hint='e.g. {"must_include": ["Maya", "the blue scarf"]}'>
                <Textarea rows={4} value={rules} onChange={(e) => setRules(e.target.value)} className="font-mono text-[11px]" />
              </Field>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex-row items-center justify-between">
              <CardTitle>Episodes</CardTitle>
              <Button size="sm" onClick={() => { setEpNumber((episodesQuery.data?.length || 0) + 1); setEpOpen(true); }}><Plus size={13} /> Episode</Button>
            </CardHeader>
            <CardContent className="space-y-2">
              {(episodesQuery.data || []).length === 0 && <p className="py-4 text-center text-[12px] text-muted">No episodes yet. Each episode is a project that inherits this series' identity.</p>}
              {(episodesQuery.data || []).map((ep) => (
                <div key={ep.id} className="flex items-center gap-3 rounded-xl border border-edge bg-white/[0.02] p-3">
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent/10 font-mono text-[11px] text-accent">{ep.number}</div>
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-[12.5px] font-medium">{ep.title}</div>
                    <div className="truncate text-[10.5px] text-muted">{ep.summary || "No summary"}</div>
                  </div>
                  {ep.project_id ? (
                    <Link href={`/projects/${ep.project_id}`}><Button size="sm" variant="secondary"><ExternalLink size={11} /> Open</Button></Link>
                  ) : (
                    <Button size="sm" variant="secondary" onClick={() => createProjectFor(ep)} disabled={creatingProject === ep.id}>
                      <Clapperboard size={11} /> {creatingProject === ep.id ? "Creating…" : "Create project"}
                    </Button>
                  )}
                  <Button variant="ghost" size="icon-sm" className="text-danger/60 hover:text-danger" onClick={() => setDeleteEpisode(ep)}><Trash2 size={12} /></Button>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle>Characters in this series</CardTitle></CardHeader>
            <CardContent>
              {(charactersQuery.data || []).length === 0 ? (
                <p className="text-[12px] leading-relaxed text-muted">No characters assigned yet. Create them in the Character studio and pick this series.</p>
              ) : (
                <div className="space-y-2">
                  {charactersQuery.data!.map((c) => (
                    <div key={c.id} className="flex items-center gap-2 text-[12px]">
                      <span className="h-2 w-2 rounded-full" style={{ background: c.colors?.shirt || "#a78bfa" }} />
                      <span className="flex-1 truncate">{c.name}</span>
                      <Badge variant="muted">{c.role || "character"}</Badge>
                    </div>
                  ))}
                </div>
              )}
              <Link href="/characters" className="mt-3 block text-[11.5px] text-accent hover:underline">Open character studio →</Link>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="space-y-2 p-4 text-[12px] text-muted">
              <div className="flex justify-between"><span>Episodes</span><span className="text-ink">{episodesQuery.data?.length || 0}</span></div>
              <div className="flex justify-between"><span>Characters</span><span className="text-ink">{charactersQuery.data?.length || 0}</span></div>
              <div className="flex justify-between"><span>Created</span><span className="text-ink">{new Date(series.created_at).toLocaleDateString()}</span></div>
            </CardContent>
          </Card>
        </div>
      </div>

      <Dialog open={epOpen} onClose={() => setEpOpen(false)} title="New episode" description="Episodes are projects that inherit the series identity.">
        <div className="space-y-3">
          <div className="grid grid-cols-[80px_1fr] gap-3">
            <Field label="Number"><Input type="number" min={1} value={epNumber} onChange={(e) => setEpNumber(Number(e.target.value) || 1)} /></Field>
            <Field label="Title"><Input autoFocus value={epTitle} onChange={(e) => setEpTitle(e.target.value)} placeholder="The Beginning" /></Field>
          </div>
          <Field label="Summary"><Textarea rows={3} value={epSummary} onChange={(e) => setEpSummary(e.target.value)} placeholder="What happens in this episode?" /></Field>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setEpOpen(false)}>Cancel</Button>
            <Button onClick={() => createEpisode.mutate()} disabled={!epTitle.trim() || createEpisode.isPending}>{createEpisode.isPending ? "Adding…" : "Add episode"}</Button>
          </div>
        </div>
      </Dialog>

      <ConfirmDialog open={!!deleteEpisode} onClose={() => setDeleteEpisode(null)} onConfirm={() => deleteEpisode && removeEpisode.mutate(deleteEpisode.id)} title={`Remove "${deleteEpisode?.title}"?`} description="The episode entry is deleted; its project stays." confirmLabel="Remove" destructive />
    </>
  );
}
