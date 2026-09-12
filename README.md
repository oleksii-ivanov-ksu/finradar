# FinRadar (ФінРадар)

Human-centred robo-advisor for a PhD dissertation: SEC filings → one-stage LLM views →
Black-Litterman portfolio → explanations traced to verbatim quotes, with the AI assistant
"Софія". Django + Celery + PostgreSQL + Redis + S3 backend, Vue 3 + Tabler frontend.
Everything runs in Docker.

## Quick start

```bash
cp .env.example .env          # fill FMP_API_KEY / OPENROUTER_API_KEY
make up                       # builds and starts db, redis, minio, backend, worker, beat, frontend
open http://localhost:5173    # UI
curl http://localhost:8000/api/health/
```

First run: `make seed` (universe = the 100 research companies + benchmarks; beat schedule). Hybrid mode: set `RESEARCH_DATA_DIR`
in `.env`, restart, then `make import-corpus ARGS="--tickers AOS AMZN"`.

Useful: `make logs S=backend`, `make sh`, `make migrate`, `make test`, `make lint`, `make fmt`.
Demo login: `POST /api/auth/demo/` (creates a demo user with a seeded portfolio). API docs: http://localhost:8000/api/docs/ · MinIO console: http://localhost:9001.

## Layout

| Path | What |
|---|---|
| `backend/` | Django project (`config/`, `core/`, `apps/*`) |
| `packages/finradar_core/` | framework-free analytics (parser, grounding, one-stage pipeline, BL) |
| `frontend/` | Vue 3 + TypeScript + Tabler |
| `docs/` | `ARCHITECTURE.md`, `DATA_MODEL.md`, `ROADMAP.md`, `UI_SPEC.md`, `prototype/` |
| `.claude/skills/` | Claude Code skills used while developing this repo |

See `CLAUDE.md` for the working rules and `docs/ROADMAP.md` for what comes next.
