# Stapel bootstrap step runner. POSIX sh - every service runs it under `sh`.
#
# Baked into each image by the service Dockerfile:
#     COPY scripts/bootstrap_lib.sh /usr/local/lib/stapel-bootstrap.sh
# and sourced by the service's bootstrap.sh:
#     . /usr/local/lib/stapel-bootstrap.sh || exit 1
#
# Verbs - every preparation step must go through one of them:
#
#     require  <label> <command...>   failure aborts the boot
#     optional <label> <command...>   failure is reported, the boot continues
#     bootstrap_done                  asserts the end state, then reports
#
# Why not a blanket `set -e`: it makes every step fatal, including the ones
# that are not, and the first time a cosmetic step takes the API down someone
# deletes the flag - which makes the next failed migration silent. Naming the
# verb per step keeps the decision in the script, where it can be argued with.
#
# The compose command is `sh bootstrap.sh && $RUN_CMD`, so a non-zero exit
# here means the server process is never reached.
#
# Output is ASCII only: `$var` followed by a multibyte character is read as
# part of the variable name by some shells, which silently blanks the value.

STAPEL_BOOT_STEPS=0
STAPEL_BOOT_DEGRADED=""

# Migrations run against the direct DB host: a pooler in transaction mode
# does not support DDL.
DB_HOST_DIRECT="${POSTGRES_HOST_DIRECT:-db}"
DB_PORT_DIRECT="${POSTGRES_PORT_DIRECT:-5432}"

db_direct() {
    POSTGRES_HOST="$DB_HOST_DIRECT" POSTGRES_PORT="$DB_PORT_DIRECT" "$@"
}

wait_for_database() {
    echo "[bootstrap] waiting for database ${DB_HOST_DIRECT}:${DB_PORT_DIRECT}"
    until pg_isready -h "$DB_HOST_DIRECT" -p "$DB_PORT_DIRECT" -U "$POSTGRES_USER"; do
        sleep 1
    done
    echo "[bootstrap] database is ready"
}

# Django's own env-driven flow (DJANGO_SUPERUSER_USERNAME/EMAIL/PASSWORD).
ensure_superuser() {
    if [ -z "${DJANGO_SUPERUSER_USERNAME:-}" ] || [ -z "${DJANGO_SUPERUSER_PASSWORD:-}" ]; then
        echo "[bootstrap] no DJANGO_SUPERUSER_* in the env, skipping"
        return 0
    fi
    # Django exits non-zero when the username already exists - that is
    # "nothing to do", not a failure.
    python manage.py createsuperuser --noinput ||
        echo "[bootstrap] superuser '${DJANGO_SUPERUSER_USERNAME}' already exists"
    # createsuperuser reads only USERNAME_FIELD and REQUIRED_FIELDS from the
    # env, and the stapel user model requires no email (phone-only projects),
    # so DJANGO_SUPERUSER_EMAIL was dropped and the SPA's email sign-in could
    # not reach the admin. Set it when the admin has none and nobody else
    # holds the address. get_user_model + email only: no schema to go stale.
    if [ -n "${DJANGO_SUPERUSER_EMAIL:-}" ]; then
        python manage.py shell -c "import os; from django.contrib.auth import get_user_model; U = get_user_model(); e = os.environ['DJANGO_SUPERUSER_EMAIL']; u = U.objects.filter(**{U.USERNAME_FIELD: os.environ['DJANGO_SUPERUSER_USERNAME']}).first(); free = u is not None and not U.objects.filter(email__iexact=e).exclude(pk=u.pk).exists(); (free and not u.email) and (setattr(u, 'email', e) or u.save(update_fields=['email']))" ||
            echo "[bootstrap] could not set the superuser email"
    fi
    return 0
}

_stapel_boot_run() {
    _kind="$1"
    _label="$2"
    shift 2
    STAPEL_BOOT_STEPS=$((STAPEL_BOOT_STEPS + 1))
    echo "[bootstrap] step: ${_label}"
    # `&&` rather than `if/then/fi`: after an `if` whose condition failed and
    # which has no `else`, `$?` is the status of the `if` statement itself,
    # which is 0. That reports every failure as "exit 0".
    "$@" && return 0
    _status=$?
    if [ "$_kind" = "require" ]; then
        echo "[bootstrap] FATAL: ${_label} failed (exit ${_status})" >&2
        echo "[bootstrap] refusing to serve on a half-prepared deployment" >&2
        exit 1
    fi
    echo "[bootstrap] DEGRADED: ${_label} failed (exit ${_status}), continuing" >&2
    STAPEL_BOOT_DEGRADED="${STAPEL_BOOT_DEGRADED} ${_label}"
    return 0
}

require() { _stapel_boot_run require "$@"; }

optional() { _stapel_boot_run optional "$@"; }

bootstrap_done() {
    # End-state assertion, not a step status. Statuses get lost - to a pipe, a
    # subshell, a future edit - so the thing that actually matters is checked
    # directly against the database: a bootstrap that reports success while
    # the schema is behind the code is not expressible.
    #
    # `migrate --check` exits non-zero on an unapplied migration and runs the
    # Django system checks on the way (no --skip-checks anywhere: it silences
    # every check, not the one in the way).
    echo "[bootstrap] verifying the schema is at head"
    db_direct python manage.py migrate --check && _stapel_boot_head=0 || _stapel_boot_head=$?
    if [ "$_stapel_boot_head" != "0" ]; then
        echo "[bootstrap] FATAL: schema is behind the code, or a system check failed" >&2
        echo "[bootstrap] refusing to serve on a half-prepared deployment" >&2
        exit 1
    fi
    if [ -n "$STAPEL_BOOT_DEGRADED" ]; then
        echo "[bootstrap] done: ${STAPEL_BOOT_STEPS} steps, DEGRADED:${STAPEL_BOOT_DEGRADED}"
    else
        echo "[bootstrap] done: ${STAPEL_BOOT_STEPS} steps, all ok"
    fi
}
