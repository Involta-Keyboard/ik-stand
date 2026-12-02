import os

# The dev secret goes into os.environ BEFORE base.py reads it, and only when
# none is exported: stapel-core's config.E001 resolves required keys from the
# environment, not from settings, so a settings-level fallback leaves
# `manage.py check` red on a bare native run. A recognizable dev marker;
# prod.py never imports this module.
if not os.environ.get("SECRET_KEY"):
    os.environ["SECRET_KEY"] = "django-insecure-ik-stand-dev-only"
if not os.environ.get("JWT_SECRET_KEY"):
    os.environ["JWT_SECRET_KEY"] = os.environ["SECRET_KEY"]

from .base import *  # noqa

DEBUG = True
ALLOWED_HOSTS += ["dev.ik-stand.local"]

# ─── Cookie transport, stated for the plain-HTTP tier ───────────────────────
# prod.py forces all three to True; this tier serves over plain HTTP (including
# dev.ik-stand.local just added above, a LAN IP, an http staging host), so all
# three are False — and SAID so rather than inherited. A browser silently drops
# a Secure cookie on a non-localhost http origin, and the failure has no error
# in it: the admin login form 403s on a CSRF cookie that was never stored, and
# a successful JWT login is followed by an anonymous next request. These are
# exactly the defaults stapel-core has been moving (#349), and a tier that
# never states them changes behaviour on a library bump.
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
JWT_COOKIE_SECURE = False

# ─── Browser WebSocket origins (stapel-core >=0.44.2) ───────────────────────
# A cookie is ambient authority: the browser attaches it to a WebSocket
# handshake started by ANY page, and sockets are protected by neither the
# same-origin policy nor CORS. So core gates the COOKIE branch on an origin
# allowlist and FAILS CLOSED — an empty list is a misconfiguration, not a
# wildcard: handshakes close 4403 and `manage.py check` reports
# `stapel_core.jwt.E001`.
#
# Core reads `STAPEL_WS_ALLOWED_ORIGINS` from the env (comma-separated), which
# the generated .env files set for the compose stack. This default covers a
# NATIVE run (Vite on :5173 talking to runserver on :8000) where no .env is
# loaded, so a developer never meets a socket that closes for a reason the
# stack could have known. prod.py inherits nothing from here.
if not STAPEL_WS_ALLOWED_ORIGINS:  # type: ignore[name-defined]  # noqa: F405
    STAPEL_WS_ALLOWED_ORIGINS = [
        "http://localhost:5173",  # Vite dev server
        "http://localhost:8000",  # runserver, when the SPA is served by Django
        "http://localhost",       # the local compose stack's nginx
    ]

# Local machine: run Celery tasks INLINE (no broker/worker required for the
# local stack to be complete — a lib's .delay() executes eagerly; errors are
# recorded on the result, never turned into a request 500).
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = False

# File mailtrap for local/dev + async-consumer tests (see tests/harness):
# outbound mail is written to var/mailtrap/ as JSON instead of hitting SMTP.
MAILTRAP_DIR = BASE_DIR / "var" / "mailtrap"
EMAIL_BACKEND = "tests.harness.mailtrap.FileMailtrapBackend"

# Dev-only frontend origin — the local stack serves the SPA through nginx on
# http://localhost (docker-compose.local.yml; the Vite dev server itself sits
# behind it on :5173, so point this at http://localhost:5173 for a native
# frontend run). Deliberately HERE and not in base.py: base is what prod.py
# and staging inherit, and a dev default leaking into them is the failure
# stapel_auth.E003 exists to catch. .env/.env.local's FRONTEND_URL wins over
# this — base already read it.
FRONTEND_URL = FRONTEND_URL or "http://localhost"

INSTALLED_APPS += ["debug_toolbar"]
MIDDLEWARE = MIDDLEWARE + ["debug_toolbar.middleware.DebugToolbarMiddleware"]
INTERNAL_IPS = ["127.0.0.1", "localhost"]


def show_toolbar(request):
    return request.method == "GET"


DEBUG_TOOLBAR_CONFIG = {
    "SHOW_TOOLBAR_CALLBACK": show_toolbar,
    "INTERCEPT_REDIRECTS": False,
}

if os.environ.get("RUN_MAIN") or os.environ.get("WERKZEUG_RUN_MAIN"):
    try:
        import debugpy
        debugpy.listen(("0.0.0.0", 5678))
        print("debugpy listening on 5678")
    except Exception:
        pass
