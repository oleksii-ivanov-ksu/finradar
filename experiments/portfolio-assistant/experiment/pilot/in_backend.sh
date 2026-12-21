#!/bin/sh
# Run a command of the pilot in FinRadar's backend container against the experiment database.
# Usage: ./in_backend.sh python /exp/pilot/seed_states.py
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
ARTICLE=$(cd "$HERE/../.." && pwd)
PROJECT=$(cd "$ARTICLE/../.." && pwd)
FINRADAR=${FINRADAR:-$PROJECT/../finradar}
RESEARCH=${RESEARCH:-$PROJECT}
EXCHANGE=${EXCHANGE:-/tmp/sofia-exchange}
QUESTION_SET=${QUESTION_SET:-pilot}
if [ "$QUESTION_SET" = main ]; then DB=sofia_main; else DB=sofia_experiment; fi
mkdir -p "$EXCHANGE" "$ARTICLE/results/$QUESTION_SET"
cd "$FINRADAR"
exec docker compose run --rm -T --no-deps \
  -e GATEWAY_KEY -e QUESTION_SET="$QUESTION_SET" -e DB="$DB" -e PYTHONPATH=/exp/pilot:/exp/code_variant:/app/backend \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -v "$ARTICLE/experiment:/exp" -v "$ARTICLE/results/$QUESTION_SET:/results" \
  -v "$RESEARCH/data:/research/data:ro" -v "$RESEARCH/config/universe.yaml:/research/universe.yaml:ro" \
  -v "$EXCHANGE:/exchange" \
  backend sh -c 'export DATABASE_URL="${DATABASE_URL%/*}/$DB"; exec "$@"' sh "$@"
