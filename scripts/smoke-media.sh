#!/bin/sh
# scripts/smoke-media.sh - a file the backend stores is served back through
# nginx, with its content type. Run against the booted local stack:
#
#   make smoke-local            # health probe + this script
#   sh scripts/smoke-media.sh [base-url]   # default http://localhost:${HTTP_PORT:-8080}
#
# Env: COMPOSE (default: the local compose command), SERVICE (default
# svc-ik-stand).
#
# What it sees: the backend's default storage (MEDIA_ROOT) and the public
# /media/ route in front of it, end to end through nginx. What it cannot see:
# stapel-cdn's upload pipeline (variants, refs, signed links) - it writes the
# file through Django's storage API, not through the upload endpoint.
set -u

BASE_URL="${1:-http://localhost:${HTTP_PORT:-8080}}"
COMPOSE="${COMPOSE:-docker compose -f docker-compose.local.yml --env-file .env.local}"
SERVICE="${SERVICE:-svc-ik-stand}"
body="${TMPDIR:-/tmp}/stapel-smoke-media.$$"
trap 'rm -f "$body"' EXIT

# A 1x1 PNG, stored under a unique name; the last stdout line is its URL.
store='import base64, uuid
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=")
name = default_storage.save("smoke/" + uuid.uuid4().hex + ".png", ContentFile(png))
print(default_storage.url(name))'
url="$($COMPOSE exec -T "$SERVICE" python manage.py shell -c "$store" 2>/dev/null | tail -n 1)"
case "$url" in
    /*) ;;
    *) echo "SMOKE MEDIA FAILED: the backend did not store a file (got: '$url')" >&2; exit 1 ;;
esac

result="$(curl -s --max-time 10 -o "$body" -w '%{http_code} %{content_type}' "$BASE_URL$url" 2>/dev/null || true)"
code="${result%% *}"
ctype="${result#* }"

name="${url#*/smoke/}"
$COMPOSE exec -T "$SERVICE" python manage.py shell -c \
    "from django.core.files.storage import default_storage; default_storage.delete('smoke/$name')" \
    >/dev/null 2>&1 || true

echo "  GET $url -> ${code:-000} ${ctype:-?}"
if [ "$code" != "200" ]; then
    echo "SMOKE MEDIA FAILED: a stored file is not served at its MEDIA_URL (http ${code:-000})" >&2
    exit 1
fi
case "$ctype" in
    image/png*) ;;
    *) echo "SMOKE MEDIA FAILED: served as '$ctype', expected image/png" >&2; exit 1 ;;
esac
if ! head -c 8 "$body" | od -An -c | grep -q 'P   N   G'; then
    echo "SMOKE MEDIA FAILED: the body is not the PNG that was stored" >&2
    exit 1
fi
echo "OK: media stored by $SERVICE is served back through nginx"
