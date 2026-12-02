#!/bin/sh
# deploy/verify-host-config.sh - config that lives OUTSIDE the repo, found at
# deploy time.
#
# INCIDENT: the same vhost's CSP existed in two layers - one file in the repo,
# one hand-edited on the host - and they drifted. Nothing in the deploy ever
# compared them, so the repo said one thing and the served site did another.
#
# What it checks, against deploy/host-config.manifest:
#   <repo-relative-path> <target-absolute-path>     one pair per line, # comments
#   1. every declared file: target content == repo content (missing on the
#      target counts as drift - the repo declares it should be there);
#   2. every managed target DIRECTORY: any file in it that no manifest line
#      declares is config outside the repo - the incident's second layer.
#
# Usage: deploy/verify-host-config.sh
# Env:   DEPLOY_HOST            ssh host; empty = the target paths are local
#        HOST_CONFIG_MANIFEST   manifest path (default deploy/host-config.manifest)
#
# Deliberately not `set -e` (same stance as verify-stand-state.sh): every
# finding is reported, then the verdict. A gate that stops at the first drift
# tells you about one of four.
set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

MANIFEST="${HOST_CONFIG_MANIFEST:-$SCRIPT_DIR/host-config.manifest}"
DEPLOY_HOST="${DEPLOY_HOST:-}"

if [ ! -f "$MANIFEST" ]; then
    echo "verify-host-config: no host-config manifest at $MANIFEST - nothing declared, nothing checked."
    exit 0
fi

run_target() {
    if [ -n "$DEPLOY_HOST" ]; then
        ssh "$DEPLOY_HOST" "$1"
    else
        sh -c "$1"
    fi
}

findings=0
finding() {
    findings=$((findings + 1))
    echo "  $*" >&2
}

WORK="${TMPDIR:-/tmp}/stapel-host-config.$$"
PAIRS="$WORK.pairs"
TARGETS="$WORK.targets"
DIRS="$WORK.dirs"
trap 'rm -f "$WORK".*' EXIT
: > "$TARGETS"
: > "$DIRS"

grep -v '^[[:space:]]*#' "$MANIFEST" | grep -v '^[[:space:]]*$' > "$PAIRS" || true

# Pass 1: collect the declared targets first, so the unmanaged sweep in pass 3
# knows the whole declared set regardless of the order lines appear in.
while read -r repo_path target_path rest; do
    [ -n "${repo_path:-}" ] || continue
    if [ "$repo_path" = "dir" ]; then
        finding "MANIFEST: the 'dir <repo-dir> <target-dir>' form is not supported in v1 - declare each file as its own <repo-path> <target-path> pair."
        continue
    fi
    if [ -z "${target_path:-}" ]; then
        finding "MANIFEST: line '$repo_path' has no target path (expected: <repo-relative-path> <target-absolute-path>)"
        continue
    fi
    echo "$target_path" >> "$TARGETS"
    dirname "$target_path" >> "$DIRS"
done < "$PAIRS"

# Pass 2: content, per declared file.
echo "verify-host-config: target=${DEPLOY_HOST:-<local>} manifest=$MANIFEST"
checked=0
while read -r repo_path target_path rest; do
    [ -n "${repo_path:-}" ] || continue
    [ "$repo_path" != "dir" ] || continue
    [ -n "${target_path:-}" ] || continue
    checked=$((checked + 1))
    if [ ! -f "$PROJECT_ROOT/$repo_path" ]; then
        finding "MANIFEST: $repo_path is declared but does not exist in the repo"
        continue
    fi
    if ! run_target "[ -f '$target_path' ]"; then
        finding "DRIFT: $target_path is MISSING on the target (the repo declares $repo_path belongs there)"
        continue
    fi
    run_target "cat '$target_path'" > "$WORK.file" 2>/dev/null
    if diff -u "$PROJECT_ROOT/$repo_path" "$WORK.file" > "$WORK.diff" 2>&1; then
        echo "  ok:    $repo_path == $target_path"
    else
        finding "DRIFT: $target_path differs from $repo_path - the host copy was edited outside the repo"
        sed -n '1,20p' "$WORK.diff" | sed 's/^/         /' >&2
    fi
    rm -f "$WORK.file" "$WORK.diff"
done < "$PAIRS"

# Pass 3: the unmanaged sweep. Every DISTINCT directory the manifest names is
# listed on the target; a file there that no manifest line declares is the
# second layer of config nobody's repo owns.
sort -u "$DIRS" > "$WORK.dirs.uniq"
while IFS= read -r d; do
    [ -n "$d" ] || continue
    # `! -type d`, not `-type f`: a hand-placed SYMLINK into another config is
    # the same second layer, and -type f would not see it.
    run_target "find '$d' -maxdepth 1 ! -type d -print 2>/dev/null || true" > "$WORK.listing"
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        if ! grep -Fxq "$f" "$TARGETS"; then
            finding "OUTSIDE THE REPO: $f lives in the managed directory $d but no manifest line declares it - config outside the repo drifts by construction (nothing in the repo can review it)."
        fi
    done < "$WORK.listing"
    rm -f "$WORK.listing"
done < "$WORK.dirs.uniq"

if [ "$findings" -ne 0 ]; then
    echo "" >&2
    echo "verify-host-config: $findings finding(s). Either the host copy is wrong (re-deploy it from the repo) or the repo is out of date (adopt the host's version into the repo, or declare the extra file in deploy/host-config.manifest). Two layers of the same config always drift." >&2
    exit 1
fi
echo "verify-host-config: OK - $checked declared file(s) match the target, no unmanaged config in the managed directories."
