# SVG Studio API

Base URL: `http://localhost:8000/api/v1` · Interactive docs: `http://localhost:8000/docs`

## Authentication

Every endpoint except `auth/register` and `auth/login` requires one of:

```
Authorization: Bearer <jwt>
Authorization: Bearer svg_<api key>
X-API-Key: svg_<api key>
```

Register/login:

```http
POST /api/v1/auth/register   {"email": "you@example.com", "password": "password123", "name": "You"}
POST /api/v1/auth/login      {"email": "you@example.com", "password": "password123"}
→ {"access_token": "...", "token_type": "bearer", "user": {...}}
```

API keys are created with `POST /api-keys` (the full key is returned once).

## Errors

`{"detail": "message"}` with 400/401/403/404/409/413/415/422/429/502. Rate limit: 120 req/min per key by default (`X-RateLimit-Remaining`).

## Resources

### Auth & account
| Method | Path | Description |
| --- | --- | --- |
| GET | `/auth/me` | Current user |
| PATCH | `/auth/me` | Update name |
| GET/POST | `/api-keys` | List / create API keys |
| DELETE | `/api-keys/{id}` | Revoke |
| GET/POST | `/webhooks` | List / create webhooks (secret shown once) |
| DELETE | `/webhooks/{id}` | Delete webhook |
| GET | `/settings` | User settings |
| PUT | `/settings` | Upsert `{key, value}` |
| DELETE | `/settings/{key}` | Delete setting |

### Projects
| Method | Path | Description |
| --- | --- | --- |
| GET/POST | `/projects` | List / create |
| GET/PATCH/DELETE | `/projects/{id}` | Read (with plan + script) / update / delete |
| GET | `/projects/{id}/scenes` | Ordered scenes |
| POST | `/projects/{id}/generate` | Run the story engine (`brief`, `duration`, `memory_ids`, …) |
| POST | `/projects/{id}/plan/apply` | Rebuild scenes from an edited plan |
| POST | `/projects/{id}/duplicate` | Deep copy |
| POST | `/projects/{id}/chat` | Project assistant |
| POST | `/projects/{id}/consistency` | Local + optional AI continuity check |
| GET | `/projects/{id}/preview?scene_id&t` | Compiled SVG frame |
| GET | `/projects/{id}/bundle` | Portable project bundle |
| POST | `/projects/restore` | Restore a bundle |

### Scenes
`POST /scenes/by-project/{project_id}` · `GET/PATCH/DELETE /scenes/{id}` ·
`POST /scenes/{id}/duplicate` · `POST /scenes/{id}/split {at_time}` ·
`POST /scenes/{id}/rebuild` (re-render from structured fields) ·
`POST /scenes/{id}/regenerate` (AI) · `POST /scenes/{id}/ai-accent` (AI SVG, sanitized) ·
`PUT /scenes/by-project/{project_id}/reorder` · `GET /scenes/{id}/svg?t=`

### Series & episodes
`GET/POST /series` · `GET/PATCH/DELETE /series/{id}` · `GET/POST /series/{id}/episodes` ·
`GET/PATCH/DELETE /episodes/{id}`

### Characters & memories
`GET/POST /characters` (`?series_id=`) · `GET/PATCH/DELETE /characters/{id}` ·
`POST /characters/{id}/poses/regenerate` · `GET /characters/{id}/svg?pose&expression` ·
`POST /characters/{id}/ai-design`
`GET/POST /memories` · `GET/PATCH/DELETE /memories/{id}` ·
`POST /memories/to-scenes {memory_ids, style, consent_cloud}`

### Assets
`GET /assets` · `POST /assets/upload` (multipart, SVG is sanitized) · `GET/DELETE /assets/{id}` ·
`GET /assets/{id}/content` · `GET /files/{storage_key}?token=` · brand kits at `/brand-kits`.

### AI providers
| Method | Path | Description |
| --- | --- | --- |
| GET | `/providers/presets` | Cloud + local presets |
| GET/POST | `/providers` | List / add (`name, kind, base_url, api_key, is_local, headers`) |
| PATCH/DELETE | `/providers/{id}` | Update / remove (keys encrypted) |
| POST | `/providers/{id}/test` | Connectivity test (`{model?}` for a chat ping) |
| GET | `/providers/{id}/models` | Live discovery |
| POST | `/providers/{id}/models/discover` | Discover and store capabilities |
| GET | `/providers/{id}/models/stored` | Stored models |
| PATCH | `/providers/{id}/models/{model_id}` | Override capabilities / context |
| GET | `/tasks` | Routable tasks |
| GET/PUT | `/routes` | Per-task model routing (`{task, provider_id, model_name, fallback_provider_id, fallback_model, params}`) |
| DELETE | `/routes/{task}` | Clear route |
| GET | `/generations` | AI call history |
| GET | `/usage` | Aggregated usage by day/provider/model |
| POST | `/generations/stream` | Token stream (`{task, messages}`) |

### MCP
`GET/POST /mcp/servers` · `PATCH/DELETE /mcp/servers/{id}` · `POST /mcp/servers/{id}/test` ·
`POST /mcp/servers/{id}/discover` · `GET /mcp/servers/{id}/tools` · `PATCH /mcp/tools/{id}` ·
`POST /mcp/tools/call {server_id, tool_name, arguments, confirmed}` ·
`GET /mcp/servers/{id}/resources` · `POST /mcp/servers/{id}/resources/read {uri}` ·
`GET /mcp/servers/{id}/prompts` · `GET /mcp/logs` · `POST /mcp/agent {message, project_id, confirmed_tool?, confirmed_arguments?}`

### Renders & exports
`POST /renders?project_id=` with `{format, width, height, fps, include_narration, include_music, burn_subtitles, music_mood}` ·
`GET /renders` · `GET /renders/{id}` · `POST /renders/{id}/cancel` · `POST /renders/{id}/retry` ·
`GET /renders/{id}/download` · `GET /exports` · `GET /exports/{id}/download`

Live progress: `ws://localhost:8000/api/v1/ws/renders/{render_id}?token=<jwt or api key>`

### Catalog
`GET /templates/scenes` · `/templates/styles` · `/templates/moods` · `/templates/aspects` ·
`/templates/voices` · `/templates/capabilities`

## Webhooks

Deliveries are `POST` requests with `X-SVG-Event`, `X-SVG-Signature` (HMAC-SHA256 of the raw body with your endpoint secret) and JSON:

```json
{"event": "render.completed", "data": {"render_id": "…", "project_id": "…", "format": "mp4"}, "timestamp": 1730000000}
```
