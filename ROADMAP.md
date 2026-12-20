# SVG Studio — Roadmap

Status legend: [x] implemented and exercised · [~] implemented, limited · [ ] planned

## Phase 1 — Foundation
- [x] Monorepo layout, root docs, env template
- [x] SQLAlchemy models + Alembic migration (SQLite default, PostgreSQL in Docker)
- [x] Auth: register/login (JWT), API keys, RBAC field
- [x] Project CRUD, asset storage abstraction

## Phase 2 — AI infrastructure
- [x] Universal provider manager (OpenAI-compatible, Anthropic, Gemini adapters)
- [x] Provider/model CRUD, connection test, model discovery
- [x] Per-task routing with fallback, usage tracking, retries
- [x] Local AI dashboard endpoints (Ollama / LM Studio / llama.cpp presets)
- [x] Deterministic template engine fallback when no AI is configured

## Phase 3 — Story engine
- [x] Brief understanding, validated story plan, script, scene generation
- [x] Series + episodes continuity context, memory shelf integration
- [x] Character studio with parametric SVG characters and poses

## Phase 4 — SVG engine
- [x] Design tokens, component library, 16+ scene templates
- [x] Animation track compiler (preview + frame-accurate render)
- [x] SVG sanitizer

## Phase 5 — Editor
- [x] Timeline (drag reorder, duplicate, delete, split, duration), layers, inspector
- [x] Playback, zoom, frame navigation, undo/redo, autosave, keyboard shortcuts

## Phase 6 — Rendering
- [x] Frame-accurate pipeline with resvg rasterization and ffmpeg encoding
- [x] MP4 / WebM / GIF / PNG sequence / SRT / script TXT / asset pack exports
- [x] Segment cache + resume, progress over WebSocket, cancellation
- [x] TTS adapters + procedural music + mixing/normalization

## Phase 7 — MCP & developer platform
- [x] MCP servers (stdio, streamable HTTP), tool/resource discovery, permissions, logs
- [x] REST API v1 with OpenAPI docs, API keys, rate limiting, webhooks

## Phase 8 — Production quality
- [x] Backend test suite (mocked AI providers, SVG, render, API, live MCP)
- [~] Docker Compose files (PostgreSQL, Redis, Celery worker profile, web + api) - written, not run here (Docker is not installed in this environment)
- [x] Deployment and developer docs
- [ ] Multi-user teams and OAuth SSO
- [ ] GPU-accelerated rasterization
