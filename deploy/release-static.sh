#!/bin/sh
# deploy/release-static.sh - the canonical releases/ + current static deploy.
#
# INCIDENT this exists to make unrepeatable: a static frontend was deployed by
# following a stale memory note about the host's layout instead of reading the
# host, and `rsync --delete` was pointed at the release ROOT. The root is where
# the `current` symlink lives, so --delete removed the live release: 15 minutes
# of 404s. Two rules, both mechanical below:
#
#   1. FACTS FIRST. `readlink <root>/current` is read from the TARGET before
#      anything happens and again after the flip. The second read is the
#      VERDICT - this script cannot report a successful deploy it did not
#      observe. A note, a runbook or a memory is never the input.
#   2. `rsync --delete` is allowed ONLY into the fresh per-release directory,
#      never against <root> (refuse_delete_over_root below).
#
# Usage: deploy/release-static.sh <built-dir> <target-root> [release-id]
# Env:   DEPLOY_HOST     ssh host; empty = <target-root> is a LOCAL path
#        KEEP_RELEASES   how many release dirs to keep (default 5)
set -eu

SRC="${1:?usage: release-static.sh <built-dir> <target-root> [release-id]}"
ROOT="${2:?usage: release-static.sh <built-dir> <target-root> [release-id]}"
ROOT="${ROOT%/}"
SRC="${SRC%/}"
DEPLOY_HOST="${DEPLOY_HOST:-}"
KEEP_RELEASES="${KEEP_RELEASES:-5}"

refuse() {
    echo "release-static: REFUSING: $*" >&2
    exit 1
}

[ -d "$SRC" ] || refuse "built dir $SRC does not exist"

# One indirection for every target-side command, so local and remote runs
# cannot diverge (and so the whole script is testable without a host).
run_target() {
    if [ -n "$DEPLOY_HOST" ]; then
        ssh "$DEPLOY_HOST" "$1"
    else
        sh -c "$1"
    fi
}

# Content hash with POSIX tools only (cksum, not sha256sum/shasum - those two
# have different names on different stands, which is how a "deterministic" id
# becomes a stand-specific one).
content_hash() {
    ( cd "$1" && find . -type f | LC_ALL=C sort | while IFS= read -r f; do
        printf '%s ' "$f"
        cksum < "$f"
    done ) | cksum | awk '{printf "%08x", $1}'
}

RELEASE_ID="${3:-}"
if [ -z "$RELEASE_ID" ]; then
    RELEASE_ID="$(date -u '+%Y%m%dT%H%M%SZ')-$(content_hash "$SRC")"
fi
DEST="$ROOT/releases/$RELEASE_ID"

# --- FACTS, read from the target, before anything changes -----------------
before="$(run_target "readlink '$ROOT/current' 2>/dev/null || true")"
echo "release-static: target=${DEPLOY_HOST:-<local>} root=$ROOT"
echo "release-static: current(before)=${before:-<none>}"

# A `current` that exists but is not a symlink means the layout is NOT the one
# this script assumes. Guessing here is the incident, so it refuses instead:
# the flip below would move the new link INTO that directory.
if run_target "[ -e '$ROOT/current' ] && [ ! -L '$ROOT/current' ]"; then
    refuse "$ROOT/current exists and is NOT a symlink. This script only manages a releases/ + current layout; it will not guess what to do with a real file/directory there. Nothing has been changed."
fi

run_target "mkdir -p '$ROOT/releases'"

# --- the --delete guard ---------------------------------------------------
refuse_delete_over_root() {
    dest="${1%/}"
    if [ "$dest" = "$ROOT" ]; then
        refuse "rsync --delete destination is the release ROOT ($ROOT). That root holds the 'current' symlink and the other releases - deleting into it is exactly the incident (15 min of 404s). --delete only ever goes inside $ROOT/releases/<id>/."
    fi
    case "$dest" in
        "$ROOT"/releases/?*) : ;;
        *) refuse "rsync --delete destination '$dest' is not inside $ROOT/releases/. --delete is allowed nowhere else." ;;
    esac
    # A symlink in the destination listing means this is not the fresh
    # per-release dir it is supposed to be (a release root, or a reused path
    # someone linked into). --delete would follow the layout down.
    links="$(run_target "find '$dest' -maxdepth 1 -type l -print 2>/dev/null | head -n 5 || true")"
    if [ -n "$links" ]; then
        refuse "rsync --delete destination '$dest' contains symlink(s): $(echo $links). This is not a fresh release directory."
    fi
}

run_target "mkdir -p '$DEST'"
refuse_delete_over_root "$DEST"

# The default id embeds the content hash, so re-running the same build is a
# no-op into the same dir. An EXPLICIT id that is already the live release is
# not: --delete then edits what is being served right now. Said out loud
# rather than refused - the runbooks do use a fixed id on purpose.
if [ "$before" = "releases/$RELEASE_ID" ]; then
    echo "release-static: NOTE - releases/$RELEASE_ID is the LIVE release; this uploads into the directory currently being served (no atomic flip is possible for it)."
fi

echo "release-static: uploading $SRC -> $DEST"
if [ -n "$DEPLOY_HOST" ]; then
    rsync -a --delete "$SRC/" "$DEPLOY_HOST:$DEST/"
else
    rsync -a --delete "$SRC/" "$DEST/"
fi

# --- the flip -------------------------------------------------------------
# `mv -Tf` (never dereference the destination) is GNU-only: on BSD/macOS mv it
# is an illegal option. And plain `mv -f newlink current` is NOT a portable
# substitute - when `current` is a symlink to a directory, both GNU mv (without
# -T) and BSD mv FOLLOW it and drop the new link INSIDE the old release, so the
# site stays on the old release while the deploy reports success. Verified on
# darwin. So: try the GNU form, fall back to `ln -sfn` (-n/-h = do not follow,
# supported by GNU, BSD and busybox ln), and let the post-fact readlink below
# be the actual verdict either way.
TMPLINK="current.flip.$$"
if ! run_target "cd '$ROOT' && ln -s 'releases/$RELEASE_ID' '$TMPLINK' && mv -Tf '$TMPLINK' current 2>/dev/null"; then
    run_target "cd '$ROOT' && rm -f '$TMPLINK'"
    run_target "cd '$ROOT' && ln -sfn 'releases/$RELEASE_ID' current"
fi

# --- POST-FACT: the verdict is what the target says, not what we did ------
after="$(run_target "readlink '$ROOT/current' 2>/dev/null || true")"
echo "release-static: current(after)=${after:-<none>}"
if [ "$after" != "releases/$RELEASE_ID" ]; then
    refuse "the flip did not take: $ROOT/current points at '${after:-<none>}', expected 'releases/$RELEASE_ID'. The new release is uploaded at $DEST; the site is NOT on it."
fi

# --- prune, only ever inside releases/ ------------------------------------
listing="$(run_target "ls -1 '$ROOT/releases' 2>/dev/null || true" | LC_ALL=C sort)"
total="$(printf '%s\n' "$listing" | grep -c '^..*$' || true)"
if [ "${total:-0}" -gt "$KEEP_RELEASES" ]; then
    prune=$((total - KEEP_RELEASES))
    printf '%s\n' "$listing" | head -n "$prune" | while IFS= read -r old; do
        [ -n "$old" ] || continue
        # never the one current points at, and never a path outside releases/
        [ "$old" != "$RELEASE_ID" ] || continue
        case "$old" in */*|..|.) continue ;; esac
        echo "release-static: pruning old release $old"
        run_target "rm -rf '$ROOT/releases/$old'"
    done
fi

echo "release-static: OK - $ROOT/current -> releases/$RELEASE_ID (kept last $KEEP_RELEASES releases)"
