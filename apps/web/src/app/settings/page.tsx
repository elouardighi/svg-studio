"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowRight, BookOpen, Cpu, KeyRound, Plug, Sparkles, UserRound } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Capabilities, User } from "@/lib/types";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/feedback";
import { Field, Input } from "@/components/ui/input";
import { useAuthStore } from "@/stores/auth";
import { toast } from "@/stores/toast";

export default function SettingsPage() {
  return (
    <AppShell>
      <Settings />
    </AppShell>
  );
}

function Settings() {
  const user = useAuthStore((s) => s.user);
  const setUser = useAuthStore((s) => s.setUser);
  const [name, setName] = useState(user?.name || "");
  const capabilities = useQuery({ queryKey: ["capabilities"], queryFn: () => api.get<Capabilities>("/templates/capabilities") });
  useEffect(() => setName(user?.name || ""), [user?.name]);

  async function saveProfile() {
    try {
      const updated = await api.patch<User>("/auth/me", { name });
      setUser(updated);
      toast.success("Profile updated");
    } catch {
      toast.error("Could not update the profile");
    }
  }

  return (
    <>
      <PageHeader title="Settings" description="Your account, AI infrastructure and developer tools." />
      <div className="grid gap-5 xl:grid-cols-[1.3fr_1fr]">
        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><UserRound size={14} className="text-accent" /> Profile</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="Name"><Input value={name} onChange={(e) => setName(e.target.value)} /></Field>
                <Field label="Email"><Input value={user?.email || ""} disabled /></Field>
              </div>
              <div className="flex items-center gap-2">
                <Badge variant="muted" className="capitalize">{user?.role}</Badge>
                <Badge variant="muted">Member since {user ? new Date(user.created_at).toLocaleDateString() : "–"}</Badge>
                <Button size="sm" className="ml-auto" onClick={saveProfile} disabled={name === user?.name}>Save</Button>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle>Intelligence & tools</CardTitle></CardHeader>
            <CardContent className="grid gap-2 sm:grid-cols-2">
              <SettingLink href="/settings/providers" icon={<Sparkles size={15} />} title="AI providers" description="Cloud and local models, per-task routing." />
              <SettingLink href="/settings/local-ai" icon={<Cpu size={15} />} title="Local AI" description="Ollama, LM Studio, llama.cpp, vLLM." />
              <SettingLink href="/settings/mcp" icon={<Plug size={15} />} title="MCP center" description="Servers, tools, permissions, logs." />
              <SettingLink href="/settings/developer" icon={<KeyRound size={15} />} title="Developer" description="API keys, webhooks, REST access." />
            </CardContent>
          </Card>
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle>This machine</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-[12.5px]">
              <Row label="SVG rasterizer" ok={!!capabilities.data?.rasterizer?.ok} detail={capabilities.data?.rasterizer?.error} />
              <Row label="FFmpeg" ok={!!capabilities.data?.ffmpeg} />
              <Row label="FFprobe" ok={!!capabilities.data?.ffprobe} />
              <Row label="MCP SDK" ok={!!capabilities.data?.mcp} />
              <div className="pt-2 text-[11px] leading-relaxed text-muted">
                Rendering is local and CPU-based. All project data lives on this machine unless you connect a cloud AI provider.
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><BookOpen size={14} className="text-accent-2" /> Documentation</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-[12.5px]">
              <Link href="/docs" className="flex items-center justify-between rounded-lg border border-edge p-2.5 transition hover:border-accent/30 hover:bg-white/[0.03]">
                <span>API & developer guide</span><ArrowRight size={13} className="text-muted" />
              </Link>
              <a href="http://localhost:8000/docs" target="_blank" rel="noreferrer" className="flex items-center justify-between rounded-lg border border-edge p-2.5 transition hover:border-accent/30 hover:bg-white/[0.03]">
                <span>OpenAPI / Swagger</span><ArrowRight size={13} className="text-muted" />
              </a>
              <div className="pt-1 text-[11px] text-muted">SVG Studio v1.0 · local-first creative platform</div>
            </CardContent>
          </Card>
        </div>
      </div>
    </>
  );
}

function Row({ label, ok, detail }: { label: string; ok: boolean; detail?: string }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <span className="text-muted">{label}</span>
      <span title={detail}><Badge variant={ok ? "success" : "warning"}>{ok ? "ready" : "missing"}</Badge></span>
    </div>
  );
}

function SettingLink({ href, icon, title, description }: { href: string; icon: React.ReactNode; title: string; description: string }) {
  return (
    <Link href={href} className="group rounded-xl border border-edge bg-white/[0.02] p-3 transition hover:border-accent/30 hover:bg-accent/[0.04]">
      <div className="flex items-center gap-2 text-[12.5px] font-medium"><span className="text-accent">{icon}</span>{title}</div>
      <p className="mt-1 text-[11px] leading-relaxed text-muted">{description}</p>
    </Link>
  );
}
