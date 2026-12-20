"use client";

import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Clapperboard,
  Cpu,
  Film,
  FolderKanban,
  ListVideo,
  MemoryStick,
  Plus,
  Sparkles,
  Users,
  Wand2,
} from "lucide-react";
import Link from "next/link";
import { api } from "@/lib/api";
import type { Capabilities, Character, Memory, Project, Provider, RenderJob } from "@/lib/types";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectCover } from "@/components/projects/project-cover";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState, PageHeader, Skeleton } from "@/components/ui/feedback";
import { Progress } from "@/components/ui/controls";
import { formatDuration, timeAgo, titleCase } from "@/lib/utils";

const STATUS_TONE: Record<string, "default" | "success" | "warning" | "danger" | "muted" | "cyan"> = {
  completed: "success",
  rendering: "cyan",
  queued: "muted",
  failed: "danger",
  cancelled: "warning",
  interrupted: "warning",
};

export default function DashboardPage() {
  return (
    <AppShell>
      <Dashboard />
    </AppShell>
  );
}

function Dashboard() {
  const projects = useQuery({ queryKey: ["projects"], queryFn: () => api.get<Project[]>("/projects") });
  const renders = useQuery({ queryKey: ["renders"], queryFn: () => api.get<RenderJob[]>("/renders") });
  const characters = useQuery({ queryKey: ["characters"], queryFn: () => api.get<Character[]>("/characters") });
  const memories = useQuery({ queryKey: ["memories"], queryFn: () => api.get<Memory[]>("/memories") });
  const providers = useQuery({ queryKey: ["providers"], queryFn: () => api.get<Provider[]>("/providers") });
  const capabilities = useQuery({ queryKey: ["capabilities"], queryFn: () => api.get<Capabilities>("/templates/capabilities") });

  const projectList = projects.data || [];
  const renderList = renders.data || [];
  const providerList = providers.data || [];
  const localProviders = providerList.filter((p) => p.is_local);
  const caps = capabilities.data;

  return (
    <>
      <PageHeader
        title="Studio dashboard"
        description="Your stories, characters and renders at a glance."
        actions={
          <Link href="/projects/new">
            <Button>
              <Plus size={15} /> New project
            </Button>
          </Link>
        }
      />

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat icon={<FolderKanban size={15} />} label="Projects" value={projects.data?.length} loading={projects.isLoading} />
        <Stat icon={<Film size={15} />} label="Renders" value={renderList.length} loading={renders.isLoading} />
        <Stat icon={<Users size={15} />} label="Characters" value={characters.data?.length} loading={characters.isLoading} />
        <Stat icon={<MemoryStick size={15} />} label="Memories" value={memories.data?.length} loading={memories.isLoading} />
      </div>

      <div className="mt-6 grid gap-5 xl:grid-cols-[1.7fr_1fr]">
        <section>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold">Recent projects</h2>
            {projectList.length > 0 && (
              <Link href="/projects/new" className="text-[12px] text-accent hover:underline">
                Start something new
              </Link>
            )}
          </div>
          {projects.isLoading ? (
            <div className="grid gap-4 sm:grid-cols-2">
              {[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-[230px]" />)}
            </div>
          ) : projectList.length === 0 ? (
            <EmptyState
              icon={<Clapperboard size={18} />}
              title="No projects yet"
              description="Describe a story, a memory or a product and SVG Studio will plan it, draw it and render it."
              action={
                <Link href="/projects/new">
                  <Button size="sm"><Wand2 size={14} /> Create your first story</Button>
                </Link>
              }
            />
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              {projectList.slice(0, 6).map((project) => (
                <Link key={project.id} href={`/projects/${project.id}`} className="group">
                  <Card className="overflow-hidden transition-all group-hover:border-accent/30 group-hover:shadow-glow">
                    <div className="p-2.5 pb-0">
                      <ProjectCover palette={project.palette} title={project.title} aspect={project.aspect} />
                    </div>
                    <CardContent className="p-4">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <h3 className="truncate text-[13.5px] font-semibold">{project.title}</h3>
                          <p className="mt-0.5 truncate text-[11.5px] text-muted">
                            {titleCase(project.story_type)} · {project.width}×{project.height} · {timeAgo(project.updated_at)}
                          </p>
                        </div>
                        <Badge variant="muted" className="shrink-0 capitalize">{project.status}</Badge>
                      </div>
                    </CardContent>
                  </Card>
                </Link>
              ))}
            </div>
          )}
        </section>

        <aside className="space-y-4">
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-2">
                <Sparkles size={14} className="text-accent" /> AI engine
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {providers.isLoading ? (
                <Skeleton className="h-10" />
              ) : providerList.length === 0 ? (
                <>
                  <p className="text-[12.5px] leading-relaxed text-muted">
                    No provider configured. Stories are structured by the built-in template engine until you add one.
                  </p>
                  <Link href="/settings/providers">
                    <Button variant="secondary" size="sm" className="w-full">Configure a provider <ArrowRight size={13} /></Button>
                  </Link>
                </>
              ) : (
                <>
                  <div className="flex items-center justify-between text-[12.5px]">
                    <span className="text-muted">Providers</span>
                    <span className="font-medium">{providerList.length}</span>
                  </div>
                  <div className="flex items-center justify-between text-[12.5px]">
                    <span className="text-muted">Local endpoints</span>
                    <span className="font-medium">{localProviders.length}</span>
                  </div>
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {providerList.slice(0, 4).map((p) => (
                      <Badge key={p.id} variant={p.is_local ? "cyan" : "default"}>{p.name}</Badge>
                    ))}
                  </div>
                  <Link href="/settings/providers">
                    <Button variant="secondary" size="sm" className="w-full">Manage routing <ArrowRight size={13} /></Button>
                  </Link>
                </>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-2">
                <Cpu size={14} className="text-accent-2" /> Rendering engine
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-[12.5px]">
              <EngineRow label="SVG rasterizer (resvg)" ok={!!caps?.rasterizer?.ok} detail={caps?.rasterizer?.error} loading={capabilities.isLoading} />
              <EngineRow label="FFmpeg encoder" ok={!!caps?.ffmpeg} loading={capabilities.isLoading} />
              <EngineRow label="MCP client" ok={!!caps?.mcp} loading={capabilities.isLoading} />
              <p className="pt-1 text-[11px] leading-relaxed text-muted/80">
                Rendering is local and CPU-based. No GPU required.
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-2">
                <ListVideo size={14} className="text-accent" /> Latest renders
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {renderList.length === 0 ? (
                <p className="text-[12px] text-muted">Nothing rendered yet. Open a project and hit Render.</p>
              ) : (
                renderList.slice(0, 4).map((job) => (
                  <div key={job.id} className="space-y-1.5">
                    <div className="flex items-center justify-between gap-2 text-[12px]">
                      <span className="truncate font-medium">{job.format.toUpperCase()} · {job.width}×{job.height}</span>
                      <Badge variant={STATUS_TONE[job.status] || "muted"} className="capitalize">{job.status}</Badge>
                    </div>
                    <Progress value={job.status === "completed" ? 100 : job.progress} tone={job.status === "failed" ? "danger" : job.status === "completed" ? "success" : "accent"} />
                    <div className="flex justify-between text-[10.5px] text-muted">
                      <span className="truncate">{job.stage}</span>
                      <span>{job.duration ? formatDuration(job.duration) : ""}</span>
                    </div>
                  </div>
                ))
              )}
              <Link href="/renders" className="block pt-1 text-[12px] text-accent hover:underline">Render manager →</Link>
            </CardContent>
          </Card>
        </aside>
      </div>
    </>
  );
}

function Stat({ icon, label, value, loading }: { icon: React.ReactNode; label: string; value?: number; loading?: boolean }) {
  return (
    <Card className="p-4">
      <div className="flex items-center gap-2 text-[11px] uppercase tracking-[0.13em] text-muted">
        <span className="text-accent">{icon}</span> {label}
      </div>
      <div className="mt-2 text-2xl font-semibold tracking-tight">
        {loading ? <Skeleton className="h-7 w-10" /> : value ?? 0}
      </div>
    </Card>
  );
}

function EngineRow({ label, ok, detail, loading }: { label: string; ok: boolean; detail?: string; loading?: boolean }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <span className="text-muted">{label}</span>
      {loading ? (
        <Skeleton className="h-4 w-14" />
      ) : (
        <Badge variant={ok ? "success" : "warning"} title={detail}>{ok ? "ready" : "missing"}</Badge>
      )}
    </div>
  );
}
