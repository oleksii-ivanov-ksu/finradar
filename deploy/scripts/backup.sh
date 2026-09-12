#!/usr/bin/env bash
# Nightly database backup: pg_dump → /opt/finradar/backups (14 days kept) → copy to the S3
# bucket under backups/ (the backend container already holds the bucket credentials).
# Installed by deploy.sh as /etc/cron.daily/finradar-backup.
set -euo pipefail
SRC=/opt/finradar/src
OUT=/opt/finradar/backups
COMPOSE="docker compose -f docker-compose.yml -f docker-compose.prod.yml"
mkdir -p "$OUT"
cd "$SRC"
name="finradar-$(date -u +%Y%m%d-%H%M%S).sql.gz"
$COMPOSE exec -T db pg_dump -U finradar -d finradar --clean --if-exists | gzip -6 > "$OUT/$name"
$COMPOSE exec -T backend python manage.py shell -c "
import sys
from django.core.files.storage import default_storage
from django.core.files.base import File
name = '$name'
with open('/dev/stdin', 'rb') as fh:
    default_storage.save('backups/' + name, File(fh))
print('uploaded backups/' + name)
" < "$OUT/$name"
find "$OUT" -name 'finradar-*.sql.gz' -mtime +14 -delete
