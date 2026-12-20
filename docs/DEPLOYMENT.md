# Deployment

## Development (no Docker)

See the Quick start in [README.md](../README.md). Two processes: `uvicorn` on :8000 and
`next dev` on :3000, plus `npm install` in `packages/renderer` for the resvg helper.

## Docker Compose

```bash
cp .env.example .env        # set a strong SECRET_KEY
docker compose up --build
```

This starts PostgreSQL, Redis, the API (with ffmpeg and Node installed in the image) and
the Next.js app. To run renders through a Celery worker instead of the API process:

```bash
docker compose --profile worker up
# and set JOB_RUNNER=celery in .env
```

## Production checklist

1. **Secrets** - set a long random `SECRET_KEY` (32+ bytes). It signs JWTs and derives the
   credential encryption key. Rotating it invalidates sessions and stored provider keys.
2. **Database** - point `DATABASE_URL` at PostgreSQL and run migrations:
   `cd apps/api && alembic upgrade head`
3. **Storage** - keep `STORAGE_DIR` on a persistent volume, or configure S3:
   `STORAGE_BACKEND=s3`, `S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`.
   (S3 requires the optional `boto3` package.)
4. **CORS** - set `CORS_ORIGINS` to your real web origin.
5. **Provider URLs** - set `ALLOW_PRIVATE_PROVIDER_URLS=false` unless you intentionally run
   local AI servers reachable from the API.
6. **Workers** - for multiple API replicas use Redis and `JOB_RUNNER=celery`, otherwise each
   process renders its own jobs.
7. **Reverse proxy** - terminate TLS in front of both apps. WebSocket upgrade must be enabled
   for `/api/v1/ws/renders/*`.
8. **Backups** - back up the database and the storage directory (or bucket). Project bundles
   (`GET /projects/{id}/bundle`) are a portable per-project backup.
9. **FFmpeg** - must include libx264, AAC and libvpx (the gyan.dev/full builds do).

## Health checks

- API: `GET /health`
- Capabilities (rasterizer, ffmpeg, MCP): `GET /api/v1/templates/capabilities` (authenticated)

## Scaling notes

- Rendering is CPU-bound; scale by adding API/worker processes (`RENDER_CONCURRENCY`).
- Scene segments are content-addressed and shared across renders, so re-renders after small
  edits only redo changed scenes.
- The frame cache lives in `storage/cache/segments`; prune it periodically if disk matters.
