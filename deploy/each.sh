#!/bin/sh
# deploy/each.sh - run a command once per list item and verify EVERY outcome.
#
# INCIDENT: `while read domain; do docker compose run certbot ...; done < list`
# — the inner command inherited (and ate) the loop's stdin, so the loop saw EOF
# after the first line and only the FIRST domain got a certificate. The check
# then read "certificate issued for the FIRST site" and accepted it as success FOR
# ALL the domains. One success must never pass for all.
#
# So, two rules, both here:
#   * every item runs with stdin detached (`</dev/null`) - the inner command
#     cannot consume the list;
#   * N inputs -> N verified outcomes. Exit 0 only if every item passed AND the
#     number of results equals the number of items; a short result table is a
#     failure in itself, not a shorter success.
#
# Usage: deploy/each.sh <list-file> <cmd> [args...]
#   Runs: <cmd> [args...] <item>    once per non-empty, non-comment line.
# Exit:  0 = all items passed; 1 = any item failed or the tally is short.
set -u

LIST="${1:?usage: each.sh <list-file> <cmd> [args...]}"
shift
if [ "$#" -lt 1 ]; then
    echo "each: no command given (usage: each.sh <list-file> <cmd> [args...])" >&2
    exit 2
fi
if [ ! -f "$LIST" ]; then
    echo "each: list file $LIST does not exist" >&2
    exit 2
fi

ITEMS="${TMPDIR:-/tmp}/stapel-each-items.$$"
trap 'rm -f "$ITEMS"' EXIT

sed 's/^[[:space:]]*//; s/[[:space:]]*$//' "$LIST" \
    | grep -v '^#' | grep -v '^$' > "$ITEMS" || true
total="$(grep -c '^' "$ITEMS" || true)"
total="${total:-0}"

if [ "$total" -eq 0 ]; then
    # "nothing was checked" is not a pass - that is the same shape of claim the
    # incident made.
    echo "each: $LIST contains no items - nothing was run, so nothing is verified." >&2
    exit 1
fi

echo "each: $total item(s) from $LIST, command: $*"

passed=0
results=0
while IFS= read -r item; do
    [ -n "$item" ] || continue
    # </dev/null is the fix: the inner command gets an empty stdin of its own
    # and can never swallow the remaining items.
    if "$@" "$item" </dev/null; then
        rc=0
    else
        rc=$?
    fi
    results=$((results + 1))
    if [ "$rc" -eq 0 ]; then
        passed=$((passed + 1))
        printf '  PASS  %s\n' "$item"
    else
        printf '  FAIL  %s (exit %s)\n' "$item" "$rc"
    fi
done < "$ITEMS"

echo "each: $passed/$total passed"

if [ "$results" -ne "$total" ]; then
    echo "each: INCOMPLETE - $results outcome(s) for $total item(s). Some items were never run; a short table is not a shorter success." >&2
    exit 1
fi
if [ "$passed" -ne "$total" ]; then
    echo "each: FAILED - $((total - passed)) of $total item(s) did not pass." >&2
    exit 1
fi
