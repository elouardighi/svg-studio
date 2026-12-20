"use client";

import { BookOpen, Boxes, Clapperboard, KeyRound, Plug, Terminal } from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import { API_URL } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/feedback";
import { Badge } from "@/components/ui/badge";

const ENDPOINT_GROUPS: [string, string, string][] = [
  ["/api/v1/projects", "Projects, plans, scenes, chat, bundles", "Create a project, generate a story, edit scenes"],
  ["/api/v1/scenes", "Individual scenes", "Update, duplicate, split, reorder, rebuild, regenerate"],
  ["/api/v1/series", "Series and episodes", "Recurring characters, palette, continuity"],
  ["/api/v1/characters", "Character studio", "Parametric SVG characters with poses"],
  ["/api/v1/memories", "Memory shelf", "Private memories to scenes"],
  ["/api/v1/assets", "Asset library", "Uploads, brand kits"],
  ["/api/v1/providers", "AI providers", "Cloud/local endpoints, models, tests"],
  ["/api/v1/routes", "Task routing", "Model per task with fallbacks"],
  ["/api/v1/mcp", "MCP center", "Servers, tools, resources, agent"],
  ["/api/v1/generations", "AI calls", "History, usage, streaming"],
  ["/api/v1/renders", "Rendering", "Start, cancel, retry, download"],
  ["/api/v1/exports", "Exports", "Video, SRT, script, asset packs"],
  ["/api/v1/templates", "Catalog", "Scene types, styles, voices, capabilities"],
];

export default function DocsPage() {
  return (
    <AppShell>
      <PageHeader title="Developer guide" description="Everything is scriptable through the versioned REST API." />
      <div className="grid gap-5 xl:grid-cols-[1.5fr_1fr]">
        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><Terminal size={14} className="text-accent" /> Quickstart</CardTitle></CardHeader>
            <CardContent className="space-y-3 text-[12px] leading-relaxed text-muted">
              <p>Create an API key in <span className="text-ink">Settings → Developer</span>, then:</p>
              <pre className="overflow-x-auto rounded-lg border border-edge bg-black/40 p-3 font-mono text-[10.5px] leading-relaxed text-ink">{`# 1. create a project
curl -X POST ${API_URL}/api/v1/projects \\
  -H "Authorization: Bearer $SVG_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"title":"Our Story","style":"dreamy","aspect":"16:9"}'

# 2. generate a story plan + scenes
curl -X POST ${API_URL}/api/v1/projects/$PROJECT/generate \\
  -H "Authorization: Bearer $SVG_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"brief":"A story about the day we met","duration":60}'

# 3. render an MP4
curl -X POST "${API_URL}/api/v1/renders?project_id=$PROJECT" \\
  -H "Authorization: Bearer $SVG_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"format":"mp4","include_music":true}'

# 4. follow progress (poll or WebSocket)
curl ${API_URL}/api/v1/renders/$RENDER -H "Authorization: Bearer $SVG_KEY"
# ws://localhost:8000/api/v1/ws/renders/$RENDER?token=$SVG_KEY`}</pre>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><Boxes size={14} className="text-accent-2" /> API surface</CardTitle></CardHeader>
            <CardContent className="space-y-1.5">
              {ENDPOINT_GROUPS.map(([path, group, what]) => (
                <div key={path} className="grid grid-cols-[1.2fr_0.8fr_1.2fr] items-baseline gap-2 rounded-lg border border-edge/60 px-2.5 py-1.5 text-[11px]">
                  <code className="truncate font-mono text-[10.5px] text-accent">{path}</code>
                  <span className="truncate text-ink">{group}</span>
                  <span className="truncate text-muted">{what}</span>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><Clapperboard size={14} className="text-accent" /> Render pipeline</CardTitle></CardHeader>
            <CardContent className="space-y-1.5 text-[12px] leading-relaxed text-muted">
              {[
                "Validate project", "Generate narration (TTS adapters)", "Compose procedural music",
                "Mix and normalize audio", "Compute the exact frame timeline", "Render SVG frames (resvg, cached per scene)",
                "Encode H.264 + AAC with ffmpeg", "Write SRT, script TXT and asset pack", "Verify output with ffprobe",
              ].map((step, i) => (
                <div key={step} className="flex items-center gap-2">
                  <span className="flex h-4.5 w-4.5 items-center justify-center rounded-full border border-edge text-[9px] text-accent">{i + 1}</span>
                  {step}
                </div>
              ))}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><KeyRound size={14} className="text-accent" /> Authentication</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-[11.5px] leading-relaxed text-muted">
              <p>Two mechanisms, same endpoints:</p>
              <code className="block rounded bg-black/40 p-2 font-mono text-[10px]">Authorization: Bearer &lt;jwt | svg_key&gt;</code>
              <code className="block rounded bg-black/40 p-2 font-mono text-[10px]">X-API-Key: svg_...</code>
              <p>JWT sessions last 24h by default. API keys are hashed at rest and revocable.</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><Plug size={14} className="text-accent-2" /> MCP</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-[11.5px] leading-relaxed text-muted">
              <p>Servers are configured over stdio or streamable HTTP. Every tool call is permission-checked: allowlists, confirmation, JSON-schema validation and filesystem-root restrictions.</p>
              <p><Badge variant="muted">POST /mcp/agent</Badge> lets the model choose one tool; pending calls return for explicit approval.</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><BookOpen size={14} className="text-accent" /> Conventions</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-[11.5px] leading-relaxed text-muted">
              <p><span className="text-ink">Errors:</span> <code>{`{"detail": "message"}`}</code> with standard HTTP codes (401, 403, 404, 409, 422, 429, 502).</p>
              <p><span className="text-ink">IDs:</span> 32-char hex strings.</p>
              <p><span className="text-ink">Timestamps:</span> UTC ISO-8601.</p>
              <p><span className="text-ink">Pagination:</span> list endpoints accept filters and bounded limits.</p>
              <p><span className="text-ink">Webhooks:</span> HMAC-SHA256 signature in <code>X-SVG-Signature</code>.</p>
            </CardContent>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
