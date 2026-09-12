# Deployment

Production runs on one Ubuntu VPS behind Cloudflare: `fin-radar.net` → landing page,
`app.fin-radar.net` → application. Both hosts are served by one frontend build
(`frontend/src/hosts.ts` decides at runtime); nginx on the host serves the static build and
proxies `/api/` and `/admin/` to gunicorn inside Docker.

```
Cloudflare ──► nginx (80/443, host)
                 ├─ fin-radar.net      → /opt/finradar/src/frontend/dist  (SPA, landing)
                 └─ app.fin-radar.net  → same dist  +  /api|/admin → 127.0.0.1:8000
                                                        /static → backend/staticfiles
docker compose (docker-compose.yml + docker-compose.prod.yml)
   backend (gunicorn) · worker · worker-ingest · beat · db · redis
   filings → DigitalOcean Spaces (S3, bucket `fin-radar`, region fra1)
```

## Server layout

| Path | What |
|---|---|
| `/opt/finradar/.env` | production secrets (mode 600, never in git) — see the production notes in `.env.example` |
| `/opt/finradar/src/` | the deployed git tree (`git archive` of one commit; `.deployed` holds the SHA) |
| `/opt/finradar/src/frontend/dist/` | `vite build` output served by nginx |
| `/opt/finradar/src/backend/staticfiles/` | `collectstatic` output (admin, API docs) |
| `/etc/nginx/sites-available/finradar.conf` | copied from `deploy/nginx/finradar.conf` (HTTPS) or `finradar-http.conf` (bootstrap) |
| `/etc/nginx/snippets/finradar/` | `deploy/nginx/snippets/*` + `cloudflare-realip.conf` |

Server preparation (done once): Docker CE + compose plugin, nginx, certbot, 4 GB swap
(`vm.swappiness=10`), ufw with `OpenSSH` and `Nginx Full`, SSH by key only, user `ubuntu`
in the `docker` group.

## docker-compose.prod.yml

Overrides for production: code baked into the images (no source bind mounts), one shared
`finradar-backend` image for backend/workers/beat, `gunicorn` instead of `runserver`,
`DJANGO_SETTINGS_MODULE=config.settings.production`, `restart: unless-stopped`, no ports
published except `127.0.0.1:8000`, MinIO moved to the `local-s3` profile (production stores
filings in an external S3 bucket — `AWS_S3_ENDPOINT_URL`, `AWS_S3_REGION_NAME`,
`AWS_STORAGE_BUCKET_NAME` and the keys in `.env`), and the `frontend` service turned into a one-shot
`npm run build` (with `VITE_LANDING_HOST` / `VITE_APP_ORIGIN` from `.env`) into
`./frontend/dist`.

## Deploy procedure

The local helper `deploy.sh` (gitignored: it carries the server address) does, for a
committed ref:

1. `git archive <ref>` → `/opt/finradar/src.new`, previous `dist`/`staticfiles` copied over so
   nginx keeps serving during the rebuild, `.env` symlinked, directories swapped.
2. `compose build backend frontend`, `up -d db redis`.
3. `manage.py migrate`, `collectstatic`, then `up -d backend worker worker-ingest beat`.
4. `compose run --rm frontend` (vite build) — `--seed` additionally runs `seed_universe`
   and `setup_periodic_tasks` on the first deploy.
5. nginx snippets and site config installed (`finradar.conf` if certificates exist,
   otherwise `finradar-http.conf`), `nginx -t`, reload; `docker image prune`.
6. Health: `/api/health/`, landing and app hosts through nginx, `compose ps`.

Other sub-commands: `env` (upload `.env.prod` as `/opt/finradar/.env`), `certbot`
(Let's Encrypt via webroot for all hosts, then switch nginx to the HTTPS config),
`db-push` (replace the server database with a `pg_dump` of the local one — the cheapest
way to carry the research corpus and the LLM views over), `logs`, `ps`, `ssh`.

Without the helper the same steps are plain `docker compose -f docker-compose.yml
-f docker-compose.prod.yml …` commands in `/opt/finradar/src`.

## Cloudflare

Both DNS records are proxied. Origin certificates come from Let's Encrypt (HTTP-01 through
the proxy), so the zone SSL mode must be **Full (strict)**; enable **Always Use HTTPS** at
the edge — the origin never redirects (a redirect would loop under "Flexible"). Visitor IPs
are restored from `CF-Connecting-IP` (`cloudflare-realip.conf`, ranges from
cloudflare.com/ips).

## Operations

- Logs: `./deploy.sh logs backend` (or any service).
- Django shell / commands: `./deploy.sh ssh`, then `cd /opt/finradar/src && docker compose
  -f docker-compose.yml -f docker-compose.prod.yml exec backend python manage.py …`.
- Backups: `pg_dump` from the `db` container; filings live in the S3 bucket. Nothing else
  on the server holds state.
- Rollback: `./deploy.sh <previous sha>`.
