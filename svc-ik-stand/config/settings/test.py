"""Hermetic test settings: sqlite in memory, in-process comm, file mailtrap.

The suite runs against nothing but the virtualenv. It layers over base, not
over local/dev: those carry the compose PostgreSQL credentials (a sandboxed
run answers `password authentication failed`, and a least-privilege role
cannot create the test database either) and django-debug-toolbar, whose SQL
panel imports GeoDjango at startup.

Tests that need PostgreSQL carry the `pg` marker and are skipped unless
STAPEL_TEST_DB points at a server:

    STAPEL_TEST_DB=postgres://user:pass@host:5432/dbname python -m pytest -m pg
"""
import os
from urllib.parse import urlparse

# Not a "django-insecure-" value: pytest-django runs with DEBUG=False, and the
# JWT provider refuses well-known placeholder secrets outside DEBUG.
os.environ.setdefault("SECRET_KEY", "ik-stand-test-only-not-a-deployment-secret-0123456789")
os.environ.setdefault("JWT_SECRET_KEY", os.environ["SECRET_KEY"])

from stapel_core.templates import strict_template_variables  # noqa: E402

from .base import *  # noqa: E402,F401,F403

DEBUG = True
FRONTEND_URL = FRONTEND_URL or "http://localhost"  # noqa: F405

_TEST_DB = os.environ.get("STAPEL_TEST_DB", "")
if _TEST_DB.startswith(("postgres://", "postgresql://")):
    _parsed = urlparse(_TEST_DB)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": (_parsed.path or "/").lstrip("/") or "ik-stand_test",
            "USER": _parsed.username or "",
            "PASSWORD": _parsed.password or "",
            "HOST": _parsed.hostname or "",
            "PORT": str(_parsed.port or ""),
        }
    }
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "ik-stand-test",
    }
}
SESSION_ENGINE = "django.contrib.sessions.backends.cache"
CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}

# Every Action, Function and Task in the test process; no broker.
STAPEL_COMM = {
    **STAPEL_COMM,  # noqa: F405
    "ACTION_TRANSPORT": "inprocess",
    "FUNCTION_TRANSPORT": "inprocess",
    "TASK_DISPATCH": "action",
}
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

# Outbound mail lands in var/mailtrap/ as JSON (tests/harness reads it).
MAILTRAP_DIR = BASE_DIR / "var" / "mailtrap"  # noqa: F405
EMAIL_BACKEND = "tests.harness.mailtrap.FileMailtrapBackend"

# A missing template variable renders as a visible marker here instead of
# Django's default empty string.
#
# The default is what turns a renamed context variable into a hole in a
# delivered email: the template still renders, the suite still passes, and only
# the message that went out has a blank where the OTP code was. 200 OK, no
# exception, nobody can log in. Scoped to tests on purpose — it is not a
# production rendering change, and a marker in a dev page is a surprise nobody
# asked for.
#
# In a test that renders, assert on it:
#
#     from stapel_core.templates import assert_no_missing_variables
#     assert_no_missing_variables(html)
#
# Note this is the NET, not the closure: it catches the variable a test happens
# to exercise. The closure for a template you override from a library is that
# library's docs/templates.json, asserted in CI
# (stapel_tools.template_contract.declared_for).
TEMPLATES = strict_template_variables(TEMPLATES)  # noqa: F405
