# SVG Studio — Architecture

SVG Studio turns ideas, memories and data into animated SVG videos. The system is a
monorepo with two deployable apps and one helper package:

```
apps/api     FastAPI backend: REST API, AI orchestration, SVG engine, renderer, MCP, jobs
apps/web     Next.js 15 frontend: dashboard, editor, provider/MCP settings, render manager
packages/renderer   Node helper that rasterizes SVG frames with @resvg/resvg-js
```

## Design principles

1. **No hardcoded AI provider.** Every model call goes through the provider manager.
2. **SVG is the document format.** Scenes are structured JSON layers; SVG is compiled from
   them. Everything the AI produces is editable, never an opaque video.
3. **Deterministic rendering.** Frame N is a pure function of the scene document and the
   timeline, so renders are resumable and cached per scene.
4. **Local-first privacy.** SQLite + local storage by default. Cloud AI is opt-in per task
   route, and memories are never sent to an external provider without explicit consent.
5. **Modular services.** AI, TTS, rasterization, storage and job execution sit behind
   interfaces that can be swapped (see `apps/api/app/services`).

## Backend layout

```
app/
  main.py              FastAPI app, lifespan, middleware, routers, WebSocket
  core/                config, security (JWT/API keys), crypto, logging, rate limit,
                       SSRF guard, SVG sanitizer, errors
  db/                  SQLAlchemy models + session (SQLite by default, PostgreSQL in Docker)
  schemas/             Pydantic request/response contracts
  api/v1/              Routers: auth, projects, series, episodes, scenes, characters,
                       memories, assets, providers, models, routes, mcp, generations,
                       renders, exports, templates, api_keys, webhooks, settings, ws
  services/
    ai/                provider manager: adapters (OpenAI-compatible, Anthropic, Gemini),
                       capabilities, discovery, fallback, usage tracking
    story/             brief understanding -> story plan -> script -> scenes -> consistency
    svg/               design tokens, component library, scene templates, animation
                       compiler, sanitizer
    characters/        parametric character generator + pose library
    render/            pipeline (validate -> assets -> audio -> frames -> encode -> verify),
                       frame renderer, ffmpeg encoder, subtitles, segment cache
    tts/               edge-tts, OpenAI, ElevenLabs, Piper, generic adapters
    music/             procedural mood-based music synthesis (numpy -> WAV)
    mcp/               stdio + streamable HTTP client, permissions, tool execution
    jobs/              in-process asyncio worker (default) or Celery (Docker profile)
    webhooks/          signed delivery
    storage/           local disk or S3-compatible
```

## Data flow: brief -> video

```
brief ──> Understanding ──> Story plan (validated JSON)
                               │
                               ├─> Script (narration, on-screen text, beats)
                               ├─> Scene documents (layers + animation tracks)
                               │      └─> SVG compilation ──> preview / rasterized frames
                               ├─> Narration (TTS adapter) + procedural music
                               └─> Render job ──> ffmpeg ──> MP4 / WebM / GIF / PNG / SRT
```

Every stage persists its output, so users edit the AI result at any point.

## AI provider system

Providers are rows in `ai_providers` (name, kind, base_url, encrypted key, headers).
Kinds: `openai_compatible`, `anthropic`, `gemini`. OpenAI-compatible covers OpenAI,
OpenRouter, DeepSeek, Groq, Mistral, xAI, Together, Fireworks, Ollama, LM Studio,
llama.cpp, LocalAI, vLLM and any custom endpoint. Model discovery uses `/models` when
the endpoint supports it (Ollama also exposes its native tags API).

`task_routes` maps each task (story_plan, script, scene_svg, narration, qa, ...) to a
provider + model + parameters, with an optional fallback route. Capabilities
(`json_mode`, `tool_calling`, `vision`, `max_context`) are detected per model and stored
in `model_configs`; the story engine degrades gracefully when a capability is missing.

## Rendering pipeline

1. Validate project (dimensions, scenes, durations).
2. Ensure assets, narration and music exist (generate what is missing).
3. Build an exact frame timeline at the project FPS (30 by default).
4. For each scene: compute a content hash, reuse cached segment frames when unchanged.
5. Render each frame: apply animation tracks to the SVG layer tree, then rasterize in
   batches through the Node resvg helper.
6. Encode with ffmpeg: H.264 + AAC MP4, WebM, GIF; mix narration + music with loudness
   normalization; burn or export subtitles (SRT).
7. Verify output (ffprobe: duration, streams) and mark the job complete.

Progress is streamed over `/api/v1/ws/renders/{job_id}`. Cancellation is cooperative
(checked between frames). Resume reuses completed scene segments after a crash.

## Security

- Provider/API/MCP credentials encrypted at rest (Fernet, key derived from `SECRET_KEY`).
- JWT session auth + hashed API keys with scopes; RBAC role on users.
- SSRF guard on provider URLs (localhost allowed only for explicitly local providers).
- SVG sanitization: allowlist of elements/attributes; scripts, event handlers and
  external references are stripped from any imported or AI-generated SVG.
- MCP tools can require confirmation; filesystem arguments are restricted to approved
  roots; each tool call is logged.
- Rate limiting middleware, upload size/type validation, audit log table.
- Background jobs never execute model output as shell commands.
