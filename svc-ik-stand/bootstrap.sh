#!/bin/sh
# Service entrypoint. Deliberately NOT `set -e`: see the step runner sourced
# below. Every step goes through `require` (failure makes this service wrong)
# or `optional` (failure makes it ugly), and `bootstrap_done` asserts the end
# state instead of trusting the step statuses.
#
# No project-specific Python here - this script only shells out to manage.py,
# so it can never go stale against the schema.
. "${STAPEL_BOOTSTRAP_LIB:-/usr/local/lib/stapel-bootstrap.sh}" || exit 1

# require: nothing below can run without the database.
require "database" wait_for_database

# require: serving on a schema the code does not match is the whole reason
# this contract exists.
require "migrations" db_direct python manage.py migrate --noinput

# optional: a missing admin account is an inconvenience, not a wrong service,
# and the step is skipped entirely when DJANGO_SUPERUSER_* is unset.
optional "superuser" ensure_superuser

# optional: a failed collectstatic serves unstyled admin pages. Making this
# fatal takes the whole API down over one asset.
optional "collectstatic" python manage.py collectstatic --noinput --clear --verbosity 0

# optional: the project's own seeds (settings.STAPEL_SEEDS, idempotent). An
# empty list runs nothing; a failed or unknown seed degrades the boot and is
# named in the log.
optional "seeds" python manage.py run_seeds

bootstrap_done
