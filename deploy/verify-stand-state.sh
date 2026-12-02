#!/bin/sh
# deploy/verify-stand-state.sh - the POST-`up` deployment gate: is the
# deployment in the state it claims to be in?
#
# A healthcheck answers "did the process bind a port". That can pass every ten
# seconds for twelve hours on a stand whose service is serving 500s because a
# migration failed at boot, and it says nothing at all about a worker that
# never started. This is what looks.
#
# Three questions, all answered against the RUNNING stack:
#
#   1. Did the containers settle? A container whose health is still `starting`
#      has not answered anything yet, so the verdict waits for it (bounded).
#   2. Is any container restarting, unhealthy, or dead non-zero? Restarts are
#      counted as a DELTA against a baseline taken before `up` - a lifetime
#      counter reported as "since this deploy" is a claim the gate did not
#      measure, which is the same defect it exists to catch.
#   3. Is any service running on a schema behind its own code? Asked with
#      `manage.py migrate --check` INSIDE each container, so the verdict comes
#      from the code that is actually running. No --skip-checks anywhere: it
#      silences every check, not the one in the way.
#
# Usage:
#   deploy/verify-stand-state.sh --baseline [env-file]   snapshot before `up`
#   deploy/verify-stand-state.sh [env-file]              the gate, after `up`
#
# Env: DOCKER, COMPOSE_FILE, SERVICES_CONF, SERVICE_PREFIX, MAX_RESTARTS,
#      SETTLE_TIMEOUT (seconds), RESTART_BASELINE (snapshot path).
#
# Deliberately not `set -e`: this gate reports every failure it finds. A gate
# that stops at the first problem tells you about one of four.
set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

MODE="check"
if [ "${1:-}" = "--baseline" ]; then
    MODE="baseline"
    shift
fi
ENV_FILE="${1:-.env}"

DOCKER="${DOCKER:-docker}"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.yml}"
SERVICES_CONF="${SERVICES_CONF:-$PROJECT_ROOT/services.conf}"
SERVICE_PREFIX="${SERVICE_PREFIX:-svc-}"
# A container may restart once or twice while a dependency comes up. Three
# restarts SINCE THE BASELINE is a loop, not a race.
MAX_RESTARTS="${MAX_RESTARTS:-3}"
SETTLE_TIMEOUT="${SETTLE_TIMEOUT:-180}"
RESTART_BASELINE="${RESTART_BASELINE:-${TMPDIR:-/tmp}/stapel-restart-baseline-$(basename "$PROJECT_ROOT")}"

compose() { $DOCKER compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" "$@"; }

container_ids() { compose ps --all -q 2>/dev/null; }

INSPECT_FMT='{{.Id}} {{.Name}} {{.State.Status}} {{.RestartCount}} {{.State.ExitCode}} {{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}'

# ── baseline mode ────────────────────────────────────────
if [ "$MODE" = "baseline" ]; then
    ids="$(container_ids)"
    {
        echo "# taken $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
        if [ -n "$ids" ]; then
            # Keyed on container ID, not name: a container recreated by the
            # deploy keeps its name but gets a fresh ID and a zeroed count, so
            # it is simply absent here and correctly reads as zero.
            $DOCKER inspect --format '{{.Id}} {{.Name}} {{.RestartCount}}' $ids 2>/dev/null
        fi
    } > "$RESTART_BASELINE"
    echo "[gate] restart baseline written to $RESTART_BASELINE"
    exit 0
fi

failures=0
fail() {
    failures=$((failures + 1))
    echo "  FAIL: $*" >&2
}

# ── service list ─────────────────────────────────────────
# Read it, then assert the count: a loop that silently stops halfway is the
# defect this gate exists to catch, so it must not have it.
services="$(sed 's/#.*//; s/[[:space:]]//g' "$SERVICES_CONF" 2>/dev/null | grep -v '^$')"
declared="$(printf '%s\n' "$services" | grep -c '^..*$')"
service_count=0
for s in $services; do service_count=$((service_count + 1)); done
if [ "$service_count" -ne "$declared" ]; then
    echo "REFUSING: parsed $service_count services from $SERVICES_CONF, file declares $declared" >&2
    exit 1
fi
echo "[gate] $service_count service(s) declared: $services"

ids="$(container_ids)"
if [ -z "$ids" ]; then
    echo "REFUSING: no containers in this compose project" >&2
    exit 1
fi

# ── 1. settle ────────────────────────────────────────────
# `starting` is not a verdict; judging it would flag every deploy. Bounded, and
# running out of time is itself a failure - not a reason to judge anyway.
echo "[gate] waiting for healthchecks to settle (max ${SETTLE_TIMEOUT}s)"
waited=0
settled=0
while :; do
    starting="$($DOCKER inspect --format "$INSPECT_FMT" $ids 2>/dev/null | grep -c ' starting$')"
    if [ "$starting" = "0" ]; then
        settled=1
        break
    fi
    [ "$waited" -ge "$SETTLE_TIMEOUT" ] && break
    sleep 5
    waited=$((waited + 5))
    ids="$(container_ids)"
done
if [ "$settled" -ne 1 ]; then
    fail "healthchecks did not settle within ${SETTLE_TIMEOUT}s ($starting container(s) still starting)"
fi

# ── 2. container state ───────────────────────────────────
echo "[gate] container state"
baseline_taken=""
if [ -f "$RESTART_BASELINE" ]; then
    baseline_taken="$(sed -n '1s/^# taken //p' "$RESTART_BASELINE")"
fi
if [ -n "$baseline_taken" ]; then
    echo "[gate]   restart delta measured against the baseline taken $baseline_taken"
else
    # Not silently skipped, and not reported as something it is not. Without a
    # baseline the only honest statement about a restart count is its lifetime
    # value, which no deploy can be blamed for.
    echo "[gate]   restart-delta check NOT ARMED: no baseline at $RESTART_BASELINE"
    echo "[gate]   lifetime restart counts are reported below as context only"
    echo "[gate]   (deploy.sh takes the baseline; run this script with --baseline before \`up\`)"
fi

states="${TMPDIR:-/tmp}/stapel-stand-state.$$"
$DOCKER inspect --format "$INSPECT_FMT" $ids > "$states" 2>/dev/null
checked=0
while read -r id name status restarts exitcode health; do
    [ -n "${id:-}" ] || continue
    checked=$((checked + 1))
    name="${name#/}"

    before=0
    if [ -n "$baseline_taken" ]; then
        before="$(awk -v want="$id" '$1 == want {print $3; exit}' "$RESTART_BASELINE")"
        before="${before:-0}"
    fi
    delta=$((restarts - before))
    [ "$delta" -lt 0 ] && delta=0

    case "$status" in
        restarting)
            fail "$name is restarting now (lifetime restart count $restarts)" ;;
        exited|dead)
            # A one-shot writer (frontend-build) exits 0 by design; anything
            # else is a container that did not survive the deploy.
            if [ "$exitcode" != "0" ]; then
                fail "$name is $status with exit code $exitcode"
            fi ;;
        running)
            if [ "$health" = "unhealthy" ]; then
                fail "$name is running but unhealthy"
            fi
            if [ -n "$baseline_taken" ]; then
                if [ "$delta" -ge "$MAX_RESTARTS" ]; then
                    fail "$name restarted $delta times since the baseline at $baseline_taken (crash loop; lifetime $restarts)"
                fi
            elif [ "$restarts" -gt 0 ]; then
                echo "  note: $name has $restarts lifetime restarts"
                echo "        (no baseline: this deploy is not implicated either way)"
            fi ;;
    esac
done < "$states"
rm -f "$states"
echo "[gate]   inspected $checked containers"

# ── 3. schema drift ──────────────────────────────────────
# A container answering 200 on a schema behind its code is the defect that
# started this. Asked of every service, and a service that cannot answer is a
# failure too - "could not check" is not "fine".
echo "[gate] schema at head"
for s in $services; do
    out="$(compose exec -T "${SERVICE_PREFIX}${s}" python manage.py migrate --check 2>&1)"
    rc=$?
    if [ "$rc" -ne 0 ]; then
        fail "${SERVICE_PREFIX}${s}: schema behind code, or a system check failed (exit $rc)"
        echo "$out" | tail -5 | sed 's/^/        /' >&2
    else
        echo "  ok:   ${SERVICE_PREFIX}${s} at head"
    fi
done

if [ "$failures" -ne 0 ]; then
    echo "[gate] REFUSING TO ACCEPT THIS DEPLOY: $failures problem(s)" >&2
    exit 1
fi
echo "[gate] deployment is in the state it claims"
