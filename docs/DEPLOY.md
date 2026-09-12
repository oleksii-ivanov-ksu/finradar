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
| `/opt/finradar/logs/` | application logs: `backend.log`, `worker.log`, `worker-ingest.log`, `beat.log`, `gunicorn-access.log` |
| `/etc/logrotate.d/finradar`, `/etc/docker/daemon.json` | from `deploy/logrotate/`, `deploy/docker/` |

Server preparation (done once): Docker CE + compose plugin, nginx, certbot, 4 GB swap
(`vm.swappiness=10`), ufw with `OpenSSH` and `Nginx Full`, SSH by key only, user `ubuntu`
in the `docker` group, unattended security upgrades (Ubuntu default).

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
   otherwise `finradar-http.conf`), logrotate / Docker log config, backup cron and certbot
   hook, `nginx -t`, reload; `docker image prune`.
6. Health: `/api/health/`, landing and app hosts through nginx, `compose ps`.

Other sub-commands: `env` (upload `.env.prod` as `/opt/finradar/.env`), `certbot`
(Let's Encrypt via webroot for both hosts, then switch nginx to the HTTPS config),
`db-push [-y]` (replace the server database with a `pg_dump` of the local one — the cheapest
way to carry the research corpus and the LLM views over), `s3-push` (mirror the local MinIO
filings bucket into the Space), `logs`, `ps`, `ssh`.

Without the helper the same steps are plain `docker compose -f docker-compose.yml
-f docker-compose.prod.yml …` commands in `/opt/finradar/src`.

## HTTPS and Cloudflare

Both DNS records are proxied by Cloudflare. The origin holds its own Let's Encrypt
certificates (`certbot certonly --webroot`, HTTP-01 through the proxy; `/.well-known/acme-challenge/`
is exempt from the HTTPS redirect), renewed by the stock `certbot.timer` with a deploy hook
that reloads nginx (`deploy/scripts/certbot-reload-nginx.sh`). TLS settings live in
`snippets/ssl.conf`. The origin redirects HTTP→HTTPS by the *visitor's* scheme (`CF-Visitor`
header, or `$scheme` for direct hits), so it never loops whatever the zone's SSL mode is.
Zone settings to keep: SSL/TLS **Full (strict)**, "Always Use HTTPS" on. Visitor IPs are
restored from `CF-Connecting-IP` (`cloudflare-realip.conf`, ranges from cloudflare.com/ips).

## Backups

`/etc/cron.daily/finradar-backup` (`deploy/scripts/backup.sh`) dumps the database
(`pg_dump --clean`, gzip) to `/opt/finradar/backups/` and copies it to the S3 bucket under
`backups/`. Snapshots older than **15 days** are deleted in both places, so the last 15
days are always available. Restore: `gunzip -c <file> | docker compose … exec -T db psql -U
finradar -d finradar` (stop backend/workers first). Filings are already in the bucket;
nothing else on the server holds state.

## Logs

Every process logs to stdout (Docker json-file driver, capped at 5 × 50 MB per container by
`daemon.json`) **and**, because `LOG_DIR=/app/logs` is set in production, to
`/opt/finradar/logs/<LOG_NAME>.log` on the host — `backend`, `worker`, `worker-ingest`,
`beat`, plus `gunicorn-access.log`. The files survive container re-creation and deploys;
logrotate rotates them daily or at 50 MB, keeps 14 generations compressed (`copytruncate`,
so writers never need to reopen). The same `RedactSecretsFilter` applies to both outputs.
nginx logs are the stock `/var/log/nginx/*.log`. Durable task history lives in the database
(`MethodRun`, `BackfillRun`); Celery results in Redis expire after a day.

## Operations

- Accounts: `manage.py delete_user <email…> [--dry-run] [--yes] [--force]` removes a user
  with every linked row (portfolios, proposals, decisions, chats, actions, profile versions,
  pseudonymous research events). "Try the demo" signs every visitor into the one shared
  read-only account `DEMO_ACCOUNT_EMAIL` (created on first use with a profile, a seeded
  portfolio and introductory chats). Its portfolio lives on through beat: a 100–200 $ deposit
  daily (`portfolios.demo_deposit`), the method computed, accepted and applied on weekdays
  after the price sync (`portfolios.demo_rebalance`), and on Mondays one company swapped
  for a strong fresh signal (`rotate: true`, never more than 10 holdings).
- Logs: `./deploy.sh logs backend` (live, any service) or `less /opt/finradar/logs/worker-ingest.log`.
- Django shell / commands: `./deploy.sh ssh`, then `cd /opt/finradar/src && docker compose
  -f docker-compose.yml -f docker-compose.prod.yml exec backend python manage.py …`.
- Rollback: `./deploy.sh <previous sha>`.
