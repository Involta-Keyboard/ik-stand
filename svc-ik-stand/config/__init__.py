# Standard Django-Celery wiring: bind every @shared_task to this project's
# configured app at startup (see config/celery.py). Guarded so a project
# whose dependency set carries no celery still boots.
try:
    from .celery import app as celery_app
except ModuleNotFoundError:  # celery not installed — nothing uses tasks
    celery_app = None

__all__ = ("celery_app",)
