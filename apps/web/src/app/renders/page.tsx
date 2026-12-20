"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Clapperboard, Download, RotateCcw, Square, Timer } from "lucide-react";
import Link from "next/link";
import { api, downloadFile, fileUrl } from "@/lib/api";
import type { Project, RenderJob } from "@/lib/types";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { EmptyState, PageHeader } from "@/components/ui/feedback";
import { Progress } from "@/components/ui/controls";
import { formatBytes, formatDuration, timeAgo } from "@/lib/utils";
import { toast } from "@/stores/toast";

const TONES: Record<string, "success" | "cyan" | "muted" | "danger" | "warning" | "default"> = {
  completed: "success", rendering: "cyan", encoding: "cyan", queued: "muted",
  failed: "danger", cancelled: "warning", interrupted: "warning",
};
const ACTIVE = ["queued", "rendering", "encoding"];

export default function RendersPage() {
  return (
    <AppShell>
      <Renders />
    </AppShell>
  );
}

function Renders() {
  const qc = useQueryClient();
  const renders = useQuery({
    queryKey: ["renders"],
    queryFn: () => api.get<RenderJob[]>("/renders"),
    refetchInterval: (q) => (q.state.data?.some((r) => ACTIVE.includes(r.status)) ? 1800 : false),
  });
  const projects = useQuery({ queryKey: ["projects"], queryFn: () => api.get<Project[]>("/projects") });
  const projectMap = new Map((projects.data || []).map((p) => [p.id, p]));

  const cancel = useMutation({
    mutationFn: (id: string) => api.post(`/renders/${id}/cancel`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["renders"] }); toast.info("Cancellation requested", "The worker stops after the current frame batch."); },
    onError: (e) => toast.error("Could not cancel", String(e)),
  });
  const retry = useMutation({
    mutationFn: (id: string) => api.post(`/renders/${id}/retry`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["renders"] }); toast.success("Render re-queued", "Cached scene segments are reused."); },
    onError: (e) => toast.error("Could not retry", String(e)),
  });

  return (
    <>
      <PageHeader
        title="Render manager"
        description="Every render runs locally in the background. Progress survives page reloads; retries resume from cached segments."
        actions={<Link href="/dashboard"><Button variant="secondary"><Clapperboard size={14} /> Render from a project</Button></Link>}
      />
      {renders.isLoading ? (
        <div className="grid gap-3 md:grid-cols-2">{[0, 1, 2, 3].map((i) => <Card key={i} className="h-36 animate-pulse" />)}</div>
      ) : (renders.data || []).length === 0 ? (
        <EmptyState icon={<Clapperboard size={18} />} title="No renders yet" description="Open a project, hit Render, and the job will appear here with live progress." />
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {renders.data!.map((job) => (
            <Card key={job.id}>
              <CardContent className="space-y-3 p-4">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="truncate text-[13px] font-semibold">{projectMap.get(job.project_id)?.title || "Project"}</div>
                    <div className="mt-0.5 flex items-center gap-1.5 text-[11px] text-muted">
                      <Timer size={10} /> {timeAgo(job.created_at)} · {job.format.toUpperCase()} · {job.width}×{job.height} · {job.fps} fps
                    </div>
                  </div>
                  <Badge variant={TONES[job.status] || "muted"} className="shrink-0 capitalize">{job.status}</Badge>
                </div>
                <Progress value={job.status === "completed" ? 100 : job.progress} tone={job.status === "failed" ? "danger" : job.status === "completed" ? "success" : "accent"} />
                <div className="flex items-center justify-between text-[11px] text-muted">
                  <span className="truncate">{job.stage}</span>
                  <span className="shrink-0 font-mono">{job.status === "completed" ? formatDuration(job.duration) : `${job.progress.toFixed(0)}%`}</span>
                </div>
                {job.error && <p className="line-clamp-2 rounded-lg border border-danger/20 bg-danger/[0.05] p-2 text-[11px] text-danger">{job.error}</p>}
                <div className="flex flex-wrap items-center gap-1.5">
                  {ACTIVE.includes(job.status) && (
                    <Button size="sm" variant="destructive" onClick={() => cancel.mutate(job.id)} disabled={cancel.isPending || job.cancel_requested}>
                      <Square size={11} /> {job.cancel_requested ? "Cancelling…" : "Cancel"}
                    </Button>
                  )}
                  {["failed", "cancelled", "interrupted"].includes(job.status) && (
                    <Button size="sm" variant="secondary" onClick={() => retry.mutate(job.id)} disabled={retry.isPending}>
                      <RotateCcw size={11} /> Retry
                    </Button>
                  )}
                  {job.status === "completed" && job.output_path && (
                    <a href={fileUrl(job.output_path)} download>
                      <Button size="sm"><Download size={11} /> Download · {formatBytes(job.output_size)}</Button>
                    </a>
                  )}
                  <Link href="/exports" className="ml-auto text-[11px] text-accent hover:underline">Exports →</Link>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
