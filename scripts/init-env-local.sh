#!/bin/sh
# Create .env.local (git-ignored) from .env.local.example: every `__generate__`
# becomes a fresh random hex string. Refuses to overwrite an existing file.
# Also creates an empty .env when there is none.
set -eu
cd "$(dirname "$0")/.."
# svc-ik-stand.yml names `.env` (the stand env) and compose refuses a missing
# env_file; locally an empty one is enough, .env.local carries the values.
if [ ! -e .env ]; then
    : > .env
    echo "init-env-local: created an empty .env (git-ignored)"
fi
if [ -e .env.local ]; then
    echo "init-env-local: .env.local already exists; delete it first to regenerate" >&2
    exit 1
fi
tmp=".env.local.tmp.$$"
trap 'rm -f "$tmp"' EXIT
: > "$tmp"
while IFS= read -r line || [ -n "$line" ]; do
    while case "$line" in *__generate__*) true ;; *) false ;; esac; do
        rnd="$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')"
        line="${line%%__generate__*}${rnd}${line#*__generate__}"
    done
    printf '%s\n' "$line" >> "$tmp"
done < .env.local.example
chmod 600 "$tmp"
mv "$tmp" .env.local
trap - EXIT
echo "init-env-local: wrote .env.local"
