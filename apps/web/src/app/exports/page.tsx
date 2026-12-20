"use client";

import { useQuery } from "@tanstack/react-query";
import { Download, FileAudio, FileJson, FileText, Film, Package } from "lucide-react";
import { api, downloadFile } from "@/lib/api";
import type { ExportItem } from "@/lib/types";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { EmptyState, PageHeader } from "@/components/ui/feedback";
import { formatBytes, timeAgo } from "@/lib/utils";
import { toast } from "@/stores/toast";

const KIND_META: Record<string, { icon: React.ReactNode; label: string }> = {
  video: { icon: <Film size={15} />, label: "Video" },
  srt: { icon: <FileText size={15} />, label: "Subtitles" },
  script: { icon: <FileText size={15} />, label: "Script" },
  assets: { icon: <Package size={15} />, label: "Asset pack" },
  audio: { icon: <FileAudio size={15} />, label: "Audio" },
  json: { icon: <FileJson size={15} />, label: "JSON" },
};

export default function ExportsPage() {
  return (
    <AppShell>
      <Exports />
    </AppShell>
  );
}

function Exports() {
  const exportsQuery = useQuery({ queryKey: ["exports"], queryFn: () => api.get<ExportItem[]>("/exports") });

  async function download(item: ExportItem) {
    try {
      await downloadFile(`/api/v1/exports/${item.id}/download`, `${item.kind}.${item.format}`);
    } catch (err) {
      toast.error("Download failed", String(err));
    }
  }

  return (
    <>
      <PageHeader title="Export manager" description="Videos, subtitles, scripts and portable asset packs produced by your renders." />
      {exportsQuery.isLoading ? (
        <div className="grid gap-3 md:grid-cols-2">{[0, 1, 2, 3].map((i) => <Card key={i} className="h-20 animate-pulse" />)}</div>
      ) : (exportsQuery.data || []).length === 0 ? (
        <EmptyState icon={<Download size={18} />} title="No exports yet" description="Every finished render automatically produces the video, an SRT subtitle file, a script and an asset pack." />
      ) : (
        <div className="grid gap-2.5 md:grid-cols-2">
          {exportsQuery.data!.map((item) => {
            const meta = KIND_META[item.kind] || { icon: <FileJson size={15} />, label: item.kind };
            return (
              <Card key={item.id}>
                <CardContent className="flex items-center gap-3 p-3.5">
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-edge bg-white/[0.03] text-accent">{meta.icon}</div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="text-[12.5px] font-medium">{meta.label}</span>
                      <Badge variant="muted" className="uppercase">{item.format}</Badge>
                    </div>
                    <div className="text-[11px] text-muted">{formatBytes(item.size_bytes)} · {timeAgo(item.created_at)}</div>
                  </div>
                  <Button size="sm" variant="secondary" onClick={() => download(item)}>
                    <Download size={12} /> Download
                  </Button>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </>
  );
}
