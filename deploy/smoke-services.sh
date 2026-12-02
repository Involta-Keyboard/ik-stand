#!/bin/sh
# deploy/smoke-services.sh - probe /api/health/ on every declared service and
# make the result the VERDICT.
#
# Two traps this is built not to have, both seen in hand-written smoke loops:
#
#   * `code="$(curl ...)"` under `set -e` - a service whose curl cannot connect
#     ends the script mid-loop. The remaining services are never probed, and
#     their absence from the output reads as "not printed" rather than "not
#     checked". Hence the probed-count assertion at the end.
#   * nothing ever compares the code to anything. A wall of 502s must not be a
#     successful deploy.
#
# Usage: deploy/smoke-services.sh [host]      # default localhost (the stand
#                                             # itself, through its own nginx)
# Env:   SERVICES_CONF, CURL_TIMEOUT (default 10)
#
# Exit 0 only if every declared service answered 200 with a schema probe in
# the body.
set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

TARGET_HOST="${1:-localhost}"
SERVICES_CONF="${SERVICES_CONF:-$PROJECT_ROOT/services.conf}"
CURL_TIMEOUT="${CURL_TIMEOUT:-10}"

services="$(sed 's/#.*//; s/[[:space:]]//g' "$SERVICES_CONF" 2>/dev/null | grep -v '^$')"
declared="$(printf '%s\n' "$services" | grep -c '^..*$')"

if [ "$declared" -eq 0 ]; then
    echo "smoke: $SERVICES_CONF declares no services - nothing to probe."
    exit 0
fi

body="${TMPDIR:-/tmp}/stapel-smoke-body.$$"
trap 'rm -f "$body"' EXIT

failures=0
probed=0
for s in $services; do
    path="/$s/api/health/"
    # `|| true`: a failed curl must not end the loop. The status is discarded
    # on purpose - %{http_code} is 000 on a connection failure, which IS the
    # verdict, and it is checked below.
    code="$(curl -sk --max-time "$CURL_TIMEOUT" -o "$body" -w '%{http_code}' "https://$TARGET_HOST$path" 2>/dev/null || true)"
    code="${code:-000}"
    if [ "$code" = "000" ]; then
        code="$(curl -s --max-time "$CURL_TIMEOUT" -o "$body" -w '%{http_code}' "http://$TARGET_HOST$path" 2>/dev/null || true)"
        code="${code:-000}"
    fi
    probed=$((probed + 1))

    verdict="ok"
    if [ "$code" != "200" ]; then
        verdict="FAIL (http $code)"
    elif ! grep -q '"schema"' "$body"; then
        # Presence only. A check whose subject is absent is indistinguishable
        # from a check that passes, so the key has to be there - that is how a
        # container still running a pre-probe image gets caught.
        #
        # The VERDICT is deliberately not read here.
        # deploy/verify-stand-state.sh asks `manage.py migrate --check` inside
        # each container, which is the authority: it uses the code that is
        # actually running. Two mechanisms answering the same question is how
        # they come to disagree.
        verdict="FAIL (no schema probe in health body - stale image?)"
    fi
    [ "$verdict" = "ok" ] || failures=$((failures + 1))
    printf "  %-16s %-28s %s  %s\n" "$s" "$path" "$code" "$verdict"
done

if [ "$probed" -ne "$declared" ]; then
    echo "SMOKE INCOMPLETE: probed $probed of $declared services" >&2
    exit 1
fi
if [ "$failures" -ne 0 ]; then
    echo "SMOKE FAILED: $failures of $declared services are not serving correctly" >&2
    exit 1
fi
echo "OK: $declared/$declared services healthy and serving a schema probe"
