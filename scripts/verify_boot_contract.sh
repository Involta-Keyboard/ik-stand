#!/bin/sh
# scripts/verify_boot_contract.sh - the boot contract, checked across every
# service in services.conf.
#
# Checks, per service:
#   1. bootstrap.sh exists, sources the step runner, and ends with bootstrap_done
#   2. bootstrap.sh does NOT use a blanket `set -e` (it makes cosmetic steps fatal)
#   3. migrations are a `require` step
#   4. no manage.py step escapes the require/optional verbs
#   5. the Dockerfile bakes the step runner into the image
#   6. the compose fragment chains bootstrap.sh into the server with &&
#   7. config/schema_health.py matches scripts/service_schema_health.py
#   8. config/urls.py registers the schema probe
#   9. the project's seeds run: an `optional "seeds"` step calls run_seeds
#
# Reports every violation, then exits non-zero. Not `set -e`: a linter that
# stops at the first finding makes you run it once per defect.
#
# Env: SERVICES_CONF   service list  (default: <root>/services.conf)
#      SERVICE_PREFIX  directory prefix per service (default: svc-)
set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CONF="${SERVICES_CONF:-$ROOT/services.conf}"
CANON="$ROOT/scripts/service_schema_health.py"
SERVICE_PREFIX="${SERVICE_PREFIX:-svc-}"
LIB_PATH="/usr/local/lib/stapel-bootstrap.sh"

violations=0
bad() {
    violations=$((violations + 1))
    echo "  $*" >&2
}

if [ ! -f "$CONF" ]; then
    echo "ERROR: no service list at $CONF" >&2
    exit 1
fi
if [ ! -f "$CANON" ]; then
    echo "ERROR: no canonical schema probe at $CANON" >&2
    exit 1
fi

# Read the list, then assert the count: a loop that silently stops halfway is
# the genre of defect this gate exists to catch, so it must not have it.
services="$(sed 's/#.*//; s/[[:space:]]//g' "$CONF" | grep -v '^$')"
declared="$(printf '%s\n' "$services" | grep -c '^..*$')"
count=0

for s in $services; do
    count=$((count + 1))
    dir="$ROOT/${SERVICE_PREFIX}${s}"
    boot="$dir/bootstrap.sh"
    dockerfile="$dir/Dockerfile"
    compose="$ROOT/${SERVICE_PREFIX}${s}.yml"
    probe="$dir/config/schema_health.py"
    urls="$dir/config/urls.py"

    if [ ! -f "$boot" ]; then
        bad "${SERVICE_PREFIX}${s}: no bootstrap.sh"
        continue
    fi

    # 1/2/3. the step runner is in use, and nothing overrides it wholesale
    grep -q "$LIB_PATH" "$boot" ||
        bad "${SERVICE_PREFIX}${s}/bootstrap.sh: does not source $LIB_PATH"
    grep -qE '^[[:space:]]*bootstrap_done[[:space:]]*$' "$boot" ||
        bad "${SERVICE_PREFIX}${s}/bootstrap.sh: no bootstrap_done (the schema-at-head assertion)"
    grep -qE '^[[:space:]]*set[[:space:]]+-[a-z]*e' "$boot" &&
        bad "${SERVICE_PREFIX}${s}/bootstrap.sh: blanket 'set -e' - it makes cosmetic steps fatal; classify each step with require/optional instead"
    grep -qE '^[[:space:]]*require[[:space:]]+"migrations"' "$boot" ||
        bad "${SERVICE_PREFIX}${s}/bootstrap.sh: migrations are not a require step"
    # 9. settings.STAPEL_SEEDS is dead config without the step that reads it
    grep -qE '^[[:space:]]*optional[[:space:]]+"seeds"[[:space:]]+python manage\.py run_seeds' "$boot" ||
        bad "${SERVICE_PREFIX}${s}/bootstrap.sh: no 'optional \"seeds\" python manage.py run_seeds' step (settings.STAPEL_SEEDS would never run)"

    # 4. no step escapes the verbs. Every manage.py invocation must be an
    #    argument to require/optional, or inside a function that is (a
    #    function body is indented; a bare step at column 0 is not).
    hits="${TMPDIR:-/tmp}/stapel-boot-contract.$$"
    grep -n "manage.py" "$boot" > "$hits" 2>/dev/null || true
    while IFS= read -r hit; do
        [ -n "$hit" ] || continue
        lineno="${hit%%:*}"
        text="${hit#*:}"
        case "$text" in
            *require\ *|*optional\ *|*'#'*) continue ;;
        esac
        printf '%s' "$text" | grep -qE '^[[:space:]]+' && continue
        bad "${SERVICE_PREFIX}${s}/bootstrap.sh:$lineno: manage.py step outside require/optional"
    done < "$hits"
    rm -f "$hits"

    # 5. the image carries the step runner
    if [ -f "$dockerfile" ]; then
        grep -q "COPY scripts/bootstrap_lib.sh $LIB_PATH" "$dockerfile" ||
            bad "${SERVICE_PREFIX}${s}/Dockerfile: does not COPY scripts/bootstrap_lib.sh to $LIB_PATH"
    else
        bad "${SERVICE_PREFIX}${s}: no Dockerfile"
    fi

    # 6. a failed bootstrap must not be stepped over by the compose command.
    #    `sh bootstrap.sh; $RUN_CMD` would start the server regardless.
    if [ -f "$compose" ]; then
        grep -qE 'sh bootstrap\.sh[[:space:]]*&&' "$compose" ||
            bad "${SERVICE_PREFIX}${s}.yml: bootstrap.sh is not chained into the server command with &&"
    else
        bad "${SERVICE_PREFIX}${s}: no ${SERVICE_PREFIX}${s}.yml"
    fi

    # 7/8. the schema probe is present, unmodified, and registered
    if [ -f "$probe" ]; then
        cmp -s "$CANON" "$probe" ||
            bad "${SERVICE_PREFIX}${s}/config/schema_health.py: diverged from scripts/service_schema_health.py"
    else
        bad "${SERVICE_PREFIX}${s}: no config/schema_health.py (schema drift would be invisible from outside)"
    fi
    if [ -f "$urls" ]; then
        grep -q "register_schema_check()" "$urls" ||
            bad "${SERVICE_PREFIX}${s}/config/urls.py: does not call register_schema_check()"
    else
        bad "${SERVICE_PREFIX}${s}: no config/urls.py"
    fi
done

if [ "$count" -ne "$declared" ]; then
    echo "ERROR: checked $count services, $CONF declares $declared" >&2
    exit 1
fi
if [ "$violations" -ne 0 ]; then
    echo "ERROR: $violations boot-contract violation(s)" >&2
    exit 1
fi
echo "OK: $count service(s) satisfy the boot contract"
