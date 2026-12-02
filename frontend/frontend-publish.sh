#!/bin/sh
# Publish dist/ into the volume mounted at /output. See the Dockerfile comment.
set -eu

OUT="${OUTPUT_DIR:-/output}"
KEEP="${FRONTEND_KEEP_PREVIOUS:-2}"
BUILD_ID="${BUILD_ID:-$(date -u +%Y%m%d%H%M%S)}"

if [ ! -d dist ]; then
    echo "frontend-publish: no dist/ — the build stage produced nothing" >&2
    exit 1
fi

mkdir -p "$OUT/$BUILD_ID"
cp -R dist/. "$OUT/$BUILD_ID/"

# Repoint. Old builds stay until pruned below, so a browser tab that loaded the
# previous index.html can still fetch its chunks.
ln -sfn "$BUILD_ID" "$OUT/current"

# Prune: keep the newest $KEEP builds BESIDES the live one. Never touch
# `current` itself, and never fail the deploy over a prune error.
if [ "$KEEP" -ge 0 ] 2>/dev/null; then
    ls -1t "$OUT" 2>/dev/null \
        | grep -v '^current$' \
        | tail -n "+$((KEEP + 2))" \
        | while read -r old; do
            [ -d "$OUT/$old" ] && rm -rf "$OUT/$old" || true
        done
fi

echo "frontend-publish: $OUT/current -> $BUILD_ID"
