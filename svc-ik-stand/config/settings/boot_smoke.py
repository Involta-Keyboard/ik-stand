"""Boot-smoke settings (R3/§44) — `make boot-smoke`, part of `make controls`.

Layers over this service's own config.settings.base (deliberately NOT
.dev/.local — see BOOT_SMOKE_SETTINGS's comment in stapel-tools) and swaps
DATABASES for Django's `dummy` backend, which raises loudly on the first
real connection attempt. `manage.py check` under this module exercises
exactly the phase a generated project's client would hit on first boot —
INSTALLED_APPS import plus every AppConfig.ready() — with no live database
reachable, proving that phase never needs one. Mirrors the minimal preset's
own config/settings_boot_smoke.py (same contract, different settings-tier
shape).

base.py's own SECRET_KEY has no fallback (only dev.py's does — "Dev
fallbacks live in dev.py; prod.py refuses to start without real values", per
base.py's own comment) and stapel_core's config.E001 system check refuses to
boot without one — resolved via ``os.environ`` directly (get_config()'s own
contract), NOT via django.conf.settings, so a plain Python assignment here
would not satisfy it. This gate must run standalone (no shell-sourced .env,
no docker) straight after `stapel-assemble`/`create-project`, so it seeds
``os.environ`` itself (only when unset — never overrides a real secret
already exported) rather than depending on dev.py's (which would also pull
in django-debug-toolbar's INSTALLED_APPS entry — see above).

What it seeds is FRESHLY GENERATED per process, not a constant. This tier
runs with DEBUG=False, which is exactly when stapel_core's prodguard demands
a real secret: it rejects anything empty, shorter than 50 characters, or
starting with `django-insecure-`/`change_me` (prodguard.E001). A constant
chosen to slip past that rule would satisfy the gate while being precisely
what the gate exists to forbid — and, sitting in a template every generated
project carries, it is the kind of value that eventually reaches a real
deploy. A random per-process value cannot: it satisfies the gate by BEING
what the gate asks for, it dies with the process, and there is nothing to
copy. Nothing is weakened by it — this module serves no traffic and its
DATABASES is Django's `dummy` backend.

FRONTEND_URL is the same story one setting over: base.py reads it from the
environment with no fallback (a default there would leak into prod — see its
comment and stapel_auth.E003), and this gate runs with DEBUG=False, which is
precisely when E003 demands a value. It is a plain Django setting, not a
get_config key, so this layer supplies it as an assignment below rather than
through os.environ — the same dev-layer-only containment the check's hint
asks for.

Never point real traffic at this module — it has no usable database.
"""
import os
import secrets

os.environ.setdefault("SECRET_KEY", secrets.token_urlsafe(48))
os.environ.setdefault("JWT_SECRET_KEY", os.environ["SECRET_KEY"])

from .base import *  # noqa: E402,F401,F403

DATABASES = {"default": {"ENGINE": "django.db.backends.dummy"}}
FRONTEND_URL = FRONTEND_URL or "http://localhost"  # noqa: F405 — gate-only, see docstring
