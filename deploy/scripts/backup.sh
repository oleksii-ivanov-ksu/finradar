#!/usr/bin/env bash
# Nightly database backup: pg_dump → /opt/finradar/backups → copy to the S3 bucket under
# backups/. Snapshots older than KEEP_DAYS are deleted in both places, so the last 15 days
# are always available. Installed by deploy.sh as /etc/cron.daily/finradar-backup.
set -euo pipefail
SRC=/opt/finradar/src
OUT=/opt/finradar/backups
KEEP_DAYS=15
COMPOSE="docker compose -f docker-compose.yml -f docker-compose.prod.yml"
mkdir -p "$OUT"
cd "$SRC"
name="finradar-$(date -u +%Y%m%d-%H%M%S).sql.gz"
$COMPOSE exec -T db pg_dump -U finradar -d finradar --clean --if-exists | gzip -6 > "$OUT/$name"
$COMPOSE exec -T -e BACKUP_NAME="$name" -e KEEP_DAYS="$KEEP_DAYS" backend python manage.py shell -c "
import os, re
from datetime import datetime, timedelta, timezone
from django.core.files.base import File
from django.core.files.storage import default_storage
name, keep = os.environ['BACKUP_NAME'], int(os.environ['KEEP_DAYS'])
with open('/dev/stdin', 'rb') as fh:
    default_storage.save('backups/' + name, File(fh))
print('uploaded backups/' + name)
cutoff = datetime.now(timezone.utc) - timedelta(days=keep)
_, files = default_storage.listdir('backups/')
for f in files:
    m = re.match(r'finradar-(\d{8}-\d{6})\.sql\.gz$', f)
    if m and datetime.strptime(m.group(1), '%Y%m%d-%H%M%S').replace(tzinfo=timezone.utc) < cutoff:
        default_storage.delete('backups/' + f)
        print('pruned backups/' + f)
" < "$OUT/$name"
find "$OUT" -name 'finradar-*.sql.gz' -mtime +$((KEEP_DAYS - 1)) -delete
echo "kept locally: $(ls "$OUT" | wc -l) snapshot(s)"
