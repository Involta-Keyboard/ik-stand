"""Schema-drift probe for /api/health/ and /api/metrics/.

Copied verbatim from ``scripts/service_schema_health.py``;
``scripts/verify_boot_contract.sh`` asserts every service's copy still matches
it byte for byte. The copy is the delivery: this module has to be importable
in the image, under a local mount, and in a native test run alike.

Three states, not two
---------------------
A bool has two values, so an inability to ask would become a negative verdict:
a database restart would make every service report drift and the alert would
fire saying something untrue. ``schema_state()`` returns AT_HEAD, BEHIND or
UNKNOWN, and each consumer is told which of the three it is looking at:

  * /api/metrics/ carries the full truth. ``<prefix>schema_at_head`` is
    emitted ONLY when the state was determined, so an unreachable database
    makes the series stop rather than drop to zero;
    ``<prefix>schema_probe_ok`` is emitted always, so "the probe cannot
    answer" is itself observable. The two alert rules read these, and only
    these.
  * /api/health/ can only say ok/error, so its bool is the conservative one:
    it reports a problem only for a positively determined BEHIND.
  * The deploy gate does not read this at all. ``manage.py migrate --check``
    inside the container is the single authority at deploy time, and two
    mechanisms answering the same question is how they come to disagree.

Registered as a NON-critical dependency check: /api/health/ keeps answering
200 while naming the state. A 503 on drift would pull every backend out of
rotation during a normal rolling migration, and with ``restart:
unless-stopped`` it would turn a failed migration into an unrecoverable loop.
The status code is a routing decision; the body and the metrics are the truth.
"""
import logging
import threading
import time

from django.conf import settings
from django.db import Error as DatabaseError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

logger = logging.getLogger(__name__)

AT_HEAD = "at_head"
BEHIND = "behind"
UNKNOWN = "unknown"

# A determined verdict is worth caching: migration files cannot change inside
# a running process. A non-answer is NOT cached - pinning "I could not tell"
# for thirty seconds makes a two-second blip outlive itself.
_TTL_SECONDS = 30

_lock = threading.Lock()
_checked_at = 0.0
_state = UNKNOWN
_registered = False


def unapplied_migrations():
    """Migrations on disk the database has not applied.

    Same definition as ``manage.py migrate --check``, deliberately: the boot
    gate, the deploy gate and this probe must not disagree about "behind".
    """
    executor = MigrationExecutor(connection)
    targets = executor.loader.graph.leaf_nodes()
    return [f"{m.app_label}.{m.name}" for m, _backwards in executor.migration_plan(targets)]


def schema_state():
    """AT_HEAD, BEHIND or UNKNOWN. Never raises."""
    global _checked_at, _state
    now = time.monotonic()
    with _lock:
        if _state is not UNKNOWN and _checked_at and now - _checked_at < _TTL_SECONDS:
            return _state
        try:
            pending = unapplied_migrations()
        except DatabaseError as exc:
            # Routine in operation - a database restart, a DNS blip. Not
            # silent: <prefix>schema_probe_ok goes to 0 and has its own rule.
            logger.warning("schema probe could not reach the database: %s", exc)
            _state = UNKNOWN
            return _state
        except Exception:
            # A broken migration graph, an inconsistent history. Still not a
            # verdict of "behind", but worth the trace.
            logger.exception("schema probe failed unexpectedly")
            _state = UNKNOWN
            return _state
        if pending:
            logger.error("schema is behind the code, unapplied migrations: %s", ", ".join(pending))
        _checked_at = now
        _state = BEHIND if pending else AT_HEAD
        return _state


def no_drift_detected():
    """Bool for /api/health/: False only when drift was positively determined.

    ``register_dependency_check`` coerces the probe with ``bool(probe())``, so
    a third value cannot be expressed there. Of the two available answers this
    is the one that is not a lie when the state is UNKNOWN: nothing has been
    detected. The distinction lives in the metrics.
    """
    return schema_state() is not BEHIND


def _metrics():
    """Prometheus fragment carrying all three states."""
    prefix = getattr(settings, "STAPEL_METRICS_PREFIX", "stapel_")
    service = getattr(settings, "SERVICE_NAME", "unknown").lower().replace(" ", "_")
    state = schema_state()
    lines = [
        f"# HELP {prefix}schema_probe_ok Whether the schema state could be determined",
        f"# TYPE {prefix}schema_probe_ok gauge",
        f'{prefix}schema_probe_ok{{service="{service}"}} {0 if state is UNKNOWN else 1}',
    ]
    if state is not UNKNOWN:
        # Deliberately absent when undetermined: a series that drops to 0
        # because the database was unreachable is the false verdict this
        # module exists to avoid.
        lines += [
            f"# HELP {prefix}schema_at_head Whether the schema is at the code's head",
            f"# TYPE {prefix}schema_at_head gauge",
            f'{prefix}schema_at_head{{service="{service}"}} {1 if state is AT_HEAD else 0}',
        ]
    return "\n".join(lines)


def register_schema_check():
    """Register the probe on /api/health/ and /api/metrics/. Idempotent."""
    global _registered
    if _registered:
        return
    from stapel_core.django.monitoring.health import (
        register_dependency_check,
        register_metrics_exporter,
    )

    register_dependency_check("schema", no_drift_detected, critical=False)
    register_metrics_exporter(_metrics)
    _registered = True
