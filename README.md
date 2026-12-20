# SVG Studio

**AI-powered animated SVG video creation.** Describe a story, a memory, a product or a dataset and SVG Studio plans it, draws it as editable vector scenes, narrates it, scores it and renders a real video locally.

![SVG Studio poster](docs/showcase/poster.png)

More in [SHOWCASE.md](SHOWCASE.md): the full scene library and character studio rendered by the engine.

SVG is the document format: every scene is a layered SVG document with editable animation tracks. The AI writes and structures content; the SVG engine composes original vector artwork from a component library; the renderer rasterizes frames with resvg and encodes them with ffmpeg.

## Highlights

- **Universal AI provider system** - OpenAI, Anthropic, Gemini, OpenRouter, DeepSeek, Groq, Mistral, xAI, Together, Fireworks, any OpenAI-compatible endpoint, plus local servers: Ollama, LM Studio, llama.cpp, LocalAI, vLLM. Per-task model routing with fallbacks. No provider is hardcoded.
- **Works without AI** - the deterministic template engine structures a brief into a full story when no provider is configured (clearly labeled).
- **Story engine** - understanding → validated plan → script → scene documents → consistency checks, with series continuity and memory-shelf context.
- **SVG engine** - design tokens, reusable characters/objects/icons, 19 scene templates, animated tracks (fade, slide, scale, draw, typewriter words), per-layer editing.
- **Editor** - timeline with drag reorder, split, duplicate, layers, inspector, animation keyframes, playback, undo/redo, autosave, keyboard shortcuts.
- **Renderer** - frame-accurate, CPU-only, resumable, per-scene cache. Exports MP4 (H.264+AAC), WebM, GIF, PNG sequence, SRT, script TXT and a portable asset pack.
- **Audio** - narration through Edge TTS / OpenAI-compatible TTS / ElevenLabs / Piper adapters and procedural mood-based music, mixed with ducking and normalization.
- **MCP center** - stdio and streamable HTTP servers, tool/resource discovery, allowlists, confirmation requirements, filesystem-root restrictions, execution logs and a permission-aware agent.
- **REST API** - versioned `/api/v1`, API keys, rate limiting, webhooks, OpenAPI docs.
- **Local-first** - SQLite and local storage by default; PostgreSQL, Redis and Celery are optional for scale.

## Requirements

- Node.js 20+ (tested on 24) and npm
- Python 3.12+
- FFmpeg + ffprobe on PATH

## Quick start (Windows / macOS / Linux)

```bash
# 1. Backend
cd apps/api
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp ../../.env.example .env          # optional: edit values
uvicorn app.main:app --reload --port 8000

# 2. Frontend (second terminal)
cd apps/web
npm install
echo NEXT_PUBLIC_API_URL=http://localhost:8000 > .env.local
npm run dev

# 3. Renderer helper (used by the backend to rasterize frames)
cd packages/renderer
npm install
```

Open http://localhost:3000, create the first account (it becomes the workspace owner) and start a project. API docs: http://localhost:8000/docs

## Docker

```bash
cp .env.example .env
docker compose up --build            # web + api + postgres + redis
docker compose --profile worker up  # optional Celery render worker
```

## Tests

```bash
cd apps/api
.venv/Scripts/python -m pytest       # 69 backend tests
cd ../web
npx tsc --noEmit && npx next build   # frontend typecheck + production build
```

The backend suite includes real end-to-end tests:

- Rendering to **MP4 (H.264+AAC), WebM, GIF and PNG sequences**, verified with ffprobe,
  including narration-free and cached second renders (content-addressed segment reuse).
- **Live MCP servers** over both stdio and streamable HTTP: discovery, tool calls,
  confirmation requirements, filesystem-root restrictions, resources.
- **AI provider orchestration** with mocked HTTP: JSON mode, model discovery, retries,
  provider fallback, usage accounting, plan validation/repair and the full
  brief → plan → script → scenes pipeline.
- API flows: auth, projects, scenes, split/reorder/duplicate, bundles, memories,
  characters, API keys, settings.

The UI was exercised in a real browser during development: sign-up, project generation,
timeline playback, scene editing with autosave, a UI-driven render with live progress and
the export manager.

## What was verified on this machine

- 69/69 backend tests pass; the frontend typechecks and builds (19 routes).
- A real 68-second MP4 was rendered through the UI and downloaded; a narrated render
  produced an H.264 + AAC file with SRT/script/asset exports.
- Both MCP transports connected to real servers and executed a tool under permissions.
- Docker Compose files are provided but were not run here (Docker is not installed in
  this environment).


## Configuration

Everything is environment-driven - see [`.env.example`](.env.example). Notable values:

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | SQLite in `storage/` | PostgreSQL supported (`postgresql+psycopg://…`) |
| `STORAGE_DIR` | `./storage` | Local storage; set `STORAGE_BACKEND=s3` for S3-compatible |
| `SECRET_KEY` | dev value | JWT + credential encryption; **change in production** |
| `ALLOW_PRIVATE_PROVIDER_URLS` | `true` | Allow localhost/LAN AI endpoints |
| `JOB_RUNNER` | `inline` | `celery` for distributed render workers |
| `FFMPEG_PATH` / `FFPROBE_PATH` | `ffmpeg` / `ffprobe` | Encoder binaries |

AI provider keys are **never** read from env: you add providers in the app UI and they are encrypted in the database.

## Project layout

```
apps/api        FastAPI backend (see ARCHITECTURE.md)
apps/web        Next.js 15 frontend
packages/renderer   Node resvg rasterizer helper
```

## Status & honest limitations

See [ROADMAP.md](ROADMAP.md) for the current state. Known limits:

- True crossfade between scenes is a fade through the background color; `cut` is instant.
- GIF/WebM exports are produced from the encoded video; PNG sequences are zipped.
- MCP stdio servers execute user-configured commands on the host (with cwd/env restrictions) - OS-level sandboxing is not portable and is not claimed.
- Narration depends on the TTS backend being reachable; renders continue without it and report a warning.
- Single-workspace multi-user teams (invites, SSO) are not implemented; the first account is the owner.
