"""Project Celery app — standard Django-Celery wiring.

Without this module every ``@shared_task`` in an installed stapel lib binds
to Celery's DEFAULT, UNCONFIGURED app (broker amqp://localhost) — the first
code path that calls ``.delay()`` (e.g. stapel-auth's login-notification
task) then 500s at runtime even though CELERY_* settings exist. Found live
by the e2e circle; part of the "generated project drives out of the box"
gate. config/__init__.py imports ``celery_app`` so the binding happens on
Django startup, and ``celery -A config worker`` (the --celery compose
blocks) finds the app.
"""
import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.base")

app = Celery("ik_stand")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
# Constructing the app makes it current only in the importing thread
# (celery._state keeps the current app thread-local). A request served on any
# other thread — runserver, gunicorn --threads, daphne — falls back to the
# process DEFAULT app, which Celery otherwise creates unconfigured
# (amqp://localhost), and the first .delay() there 500s. Make this the
# default for every thread.
app.set_default()
