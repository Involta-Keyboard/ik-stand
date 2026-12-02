"""Django settings for svc-ik-stand service."""
from stapel_core.django.settings import *  # type: ignore  # noqa
import os
from pathlib import Path

from stapel_core.django.openapi.swagger import get_spectacular_settings

SERVICE_NAME = "Involta Keyboard Stand"
URL_PREFIX = "ik-stand/"
CSRF_COOKIE_NAME = "csrftoken_ik-stand"
SESSION_COOKIE_NAME = "stapel_sid_ik-stand"
BASE_DIR = Path(__file__).resolve().parent.parent.parent

with open(BASE_DIR / "version.txt") as v_file:
    APP_VERSION_NUMBER = v_file.read().strip()

# THE CONTAINER'S PATHS ARE THE CONTAINER'S, not this file's. Compose mounts
# the shared volumes at /app/staticfiles and /app/media and sets these two env
# vars to point into them; off the container — a laptop, CI, a scaffold test —
# there is no /app and its nearest existing ancestor is /, owned by root. A
# hardcoded container path therefore made `manage.py check` fail everywhere
# that is not a container, which is where the check is most often run.
#
# `stapel_core.storage` (E001/E002) refuses a storage root it cannot create or
# write, and it is right to: a service whose media root is unwritable does not
# fail, it runs DEGRADED — every upload raising PermissionError while the API
# answers 2xx. The fix is a default that is writable wherever the project is
# checked out, not a quieter gate.
STATIC_ROOT = os.getenv("STATIC_ROOT", str(BASE_DIR / "var" / "staticfiles" / "ik-stand"))
STATIC_URL = "/staticfiles/ik-stand/"
STATICFILES_DIRS = get_staticfiles_dirs(BASE_DIR)
MEDIA_ROOT = os.getenv("MEDIA_ROOT", str(BASE_DIR / "var" / "media" / "ik-stand"))
MEDIA_URL = "/media/ik-stand/"

# Dev fallbacks live in dev.py; prod.py refuses to start without real values.
SECRET_KEY = os.getenv("SECRET_KEY", "")
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", SECRET_KEY)
ALLOWED_HOSTS = ALLOWED_HOSTS + ["svc-ik-stand"]  # type: ignore[name-defined]

# Public origin of THIS project's frontend — the base every off-session
# redirect a Stapel module builds: stapel-auth's SSO callback, magic link, QR
# account-conflict, OTP-challenge continuation and security email/phone
# verification links; stapel-billing's Stripe checkout/portal return URLs;
# stapel-notifications' link rendering. All three resolve it through the same
# ladder (STAPEL_<MOD>["FRONTEND_URL"] -> this flat setting -> the FRONTEND_URL
# env var), so one value here wires all of them.
#
# NO fallback in this shared base ON PURPOSE: prod.py and staging inherit this
# module, and a dev-friendly default here (http://localhost:3000 and friends)
# would silently send real users' auth redirects to a developer's laptop
# instead of failing loudly. That is exactly what stapel_auth.E003 refuses to
# boot on with DEBUG=False — the dev fallback lives in dev.py, the real origin
# comes from .env (FRONTEND_URL, written at project creation).
FRONTEND_URL = os.getenv("FRONTEND_URL", "")

# Prefix of the dedicated auth service (e.g. "auth") when running in a
# multi-service stack. Leave empty to use Django's own admin login. Canonical
# name (read by stapel_core.django.mounts / AdminLoginRedirectMiddleware) —
# do not rename without updating both sides.
STAPEL_AUTH_SERVICE_PREFIX = os.getenv("STAPEL_AUTH_SERVICE_PREFIX", "")

# ─── Identity trust: whose users are these? ─────────────────────────────────
# What happens when a VALID token names a user_id this database has no row
# for. There are exactly two roles and this service must state which it is:
#
#   ISSUER   — it mints the tokens and owns the user table (it installs
#              stapel_auth). An unknown subject in a token it signed itself is
#              a STALE token; materialising a row from it would forge an
#              account nobody registered. -> False
#   CONSUMER — it verifies a neighbouring auth service's tokens and has no
#              sign-up of its own. The local row is a shadow copy keyed by the
#              issuer's id; refusing to create it answers 401 to every user
#              who registered after this service last saw them. -> True
#
# This service is a token ISSUER, hence the value below. Flip it the day
# the roles swap — i.e. if this service starts (or stops) being the one that
# issues tokens and owns the accounts.
#
# Stated here ALWAYS, in both roles, on purpose. stapel-core flipped this
# default in a MINOR release (0.24: True -> False) and every service that had
# never answered the question changed mode on a version bump with no boot-time
# signal: seven of eight services began answering 401 to every new sign-up,
# visible only as "JWT Auth Failed - User creation failed" once per request
# (a client fleet, 2026-08-15..16). A service must say which it is, and keep
# saying it across core versions — stapel-config-lint CFG007 refuses one that
# mounts Stapel JWT auth and leaves this line out.
JWT_CREATE_USERS_FROM_TOKEN = False

# Base the OAuth callback URL is built on — the value registered with Google /
# GitHub / any provider as an allowed redirect_uri. NOT derived from the
# request: build_absolute_uri() reads Host and X-Forwarded-Proto, so behind a
# proxy whose forwarded header the deployment has not opted into trusting
# (STAPEL_TRUST_PROXY_SSL_HEADER, see .env) it composes http:// and the
# provider refuses the handshake — the second half of the same 2026-08-16
# incident. A contract with a third party is configuration, not a header.
# Empty = fall back to the request-derived URI (fine for a single-origin dev
# run; set it on every stand).
OAUTH_CALLBACK_BASE_URL = os.getenv("OAUTH_CALLBACK_BASE_URL", "")

INSTALLED_APPS = COMMON_INSTALLED_APPS + [
    "stapel_auth",
    "stapel_cdn",
    "stapel_agent",
    "stapel_docs",
    "stapel_recordings",
    "apps.ik_stand",
]

# auth: non-default capability axes only — defaults live in stapel_auth/conf.py;
# the full axis list is stapel-auth/docs/capabilities.json (emitted by `make contract`).
STAPEL_AUTH = {
    "AUTH_PHONE_LOGIN": False,
    "AUTH_EMAIL_LOGIN": False,
    "AUTH_PASSWORD_LOGIN": True,
    "AUTH_OAUTH_LOGIN": False,
    "AUTH_MAGIC_LINK_LOGIN": False,
    "AUTH_SSO_LOGIN": False,
    "AUTH_PASSKEY_LOGIN": False,
    "AUTH_QR_LOGIN": False,
    "AUTH_PHONE_REGISTRATION": False,
    "AUTH_EMAIL_REGISTRATION": False,
    "AUTH_OAUTH_REGISTRATION": False,
    "AUTH_SSO_REGISTRATION": False,
    "AUTH_ANONYMOUS": False,
}

# cdn: non-default capability axes only — defaults live in stapel_cdn/conf.py;
# the full axis list is stapel-cdn/docs/capabilities.json (emitted by `make contract`).
STAPEL_CDN = {
    "ASSET_TYPES": ('avatar',),
    "ENABLED_SUBMODULES": ('images',),
    # What this deployment promises to decode. libvips is stapel-cdn's ONE
    # image decoder (0.10) — the upload guard and the processing pipeline
    # ask the same engine — so an extension listed here that this build
    # cannot read is accepted by the allowlist and then refused with
    # error.503.image_decoder_unavailable, which reads to the uploader as
    # their file being rejected. stapel_cdn.checks.E004 fails
    # `manage.py check` on exactly that mismatch, at boot.
    # This list is the portable web set: it holds on a plain
    # `pip install pyvips[binary]` (no apt libvips) as well as in this
    # project's own Dockerfile. The library default also offers .bmp,
    # which libvips reads ONLY through the ImageMagick module — hence its
    # absence here, not an oversight.
    # TO WIDEN: add the extension AND install its decoder in the image
    # (.bmp -> libvips + vips-magick.so/libmagickcore; .tif/.tiff ->
    # tiffload, already in most builds; .jxl -> libjxl; .svg -> librsvg),
    # then run `manage.py check`: E004 names anything the build cannot
    # honour before a single upload is refused.
    "ALLOWED_IMAGE_EXTENSIONS": ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.avif', '.heic', '.heif'),
}

# recordings: non-default capability axes only — defaults live in stapel_recordings/conf.py;
# the full axis list is stapel-recordings/docs/capabilities.json (emitted by `make contract`).
STAPEL_RECORDINGS = {
    "OWNERSHIP": 'user',
}

# ─── Deployment posture (--auth-model internal) ─────────────────────────────
# Who may get an account here and whether the deployment is launched. The
# preset's values are spread UNDER any explicit STAPEL_AUTH / STAPEL_WORKSPACES
# key above; stapel_core.presets.E001/W001 report every difference at boot.
# The stage comes from STAPEL_POSTURE_STAGE: "prototype" in .env.local (mock
# OTP is allowed, the local object store is fetched over http), "live" on any
# deployed stand and when the variable is absent. A stand that keeps a
# prototype relaxation on "live" fails boot with a security-critical error.
from stapel_core.django.presets import private_space  # noqa: E402

_POSTURE = private_space(
    door="invite_only", stage=os.getenv("STAPEL_POSTURE_STAGE", "live").strip() or "live"
)
STAPEL_POSTURE = _POSTURE["STAPEL_POSTURE"]
STAPEL_AUTH = {**_POSTURE["STAPEL_AUTH"], **globals().get("STAPEL_AUTH", {})}
STAPEL_WORKSPACES = {**_POSTURE["STAPEL_WORKSPACES"], **globals().get("STAPEL_WORKSPACES", {})}


MIDDLEWARE = COMMON_MIDDLEWARE

ROOT_URLCONF = "config.urls"
TEMPLATES = get_common_templates(BASE_DIR)
WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": get_default_database("stapel_ik_stand"),
}

CACHES = {
    "default": {
        **DEFAULT_CACHE,
        "KEY_PREFIX": "ik-stand",
    }
}

# URL *name*, not a hardcoded path (house convention: absolute paths break
# under a mount prefix; Django's resolve_url() reverses names lazily).
LOGIN_REDIRECT_URL = "admin:index"
AUTH_USER_MODEL = "users.User"

FILE_UPLOAD_MAX_MEMORY_SIZE = 50 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 50 * 1024 * 1024

# Inter-module communication (see docs: module-communication.md).
# Action/Function transports follow the project's broker choice; env vars
# override for per-deployment tuning.
STAPEL_COMM = {
    "ACTION_TRANSPORT": os.getenv("STAPEL_ACTION_TRANSPORT", "inprocess"),
    "FUNCTION_TRANSPORT": os.getenv("STAPEL_FUNCTION_TRANSPORT", "inprocess"),
    # "bus" sends task.* events through the broker (STAPEL_BUS_BACKEND)
    # even when Actions stay in-process — long-running Tasks execute in a
    # dedicated worker instead of the web process.
    "TASK_DISPATCH": os.getenv("STAPEL_TASK_DISPATCH", "action"),
    "NATS_URL": os.getenv("NATS_URL", "nats://nats:4222"),
}

CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", os.getenv("REDIS_URL", "redis://redis:6379/0"))
CELERY_RESULT_BACKEND = CELERY_BROKER_URL
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "UTC"
CELERY_TASK_DEFAULT_QUEUE = "ik-stand"

SPECTACULAR_SETTINGS = get_spectacular_settings(
    title="Involta Keyboard Stand API",
    description="Involta Keyboard Stand service API",
    version="1.0.0",
)

# The project's own seed commands, run in order by `manage.py run_seeds` (the
# `optional "seeds"` step of bootstrap.sh: after the reference-data seeds,
# before the starter catalog, which then loads only if no categories exist). Each one
# is a management command and must be idempotent: bootstrap runs it on every
# start.
STAPEL_SEEDS: list[str] = []

# --- Involta Keyboard stand: ASR engine wiring --------------------------------
# Every engine model is a whisper-http registration pinned to its id
# (apps/ik_stand/stt.py). Russian goes to GigaAM first, then Parakeet; the
# rest defaults to Parakeet v3 (RU+EN). Change routing here, not in code.
# Dotted paths, not imports: settings must not import stapel_agent.
_IK_STT_PROVIDERS = {
    f"ik-{mid}": f"apps.ik_stand.stt.{cls}"
    for mid, cls in [
        ("gigaam-v3-e2e-rnnt", "GigaAmV3E2eRnnt"),
        ("gigaam-v3-e2e-ctc", "GigaAmV3E2eCtc"),
        ("parakeet-tdt-0.6b-v3", "ParakeetTdtV3"),
        ("whisper-small", "WhisperSmall"),
        ("whisper-large-v3-turbo", "WhisperTurbo"),
    ]
}

STAPEL_AGENT = {
    "WHISPER_BASE_URL": os.getenv("WHISPER_BASE_URL", "http://ik-engine:8090/v1"),
    "WHISPER_API_KEY": os.getenv("IK_API_KEY", ""),
    "STT_PROVIDERS": _IK_STT_PROVIDERS,
    "DEFAULT_STT_PROVIDER": "ik-parakeet-tdt-0.6b-v3",
    "STT_LANGUAGE_ROUTES": {
        "ru": ["ik-gigaam-v3-e2e-rnnt", "ik-parakeet-tdt-0.6b-v3"],
        "en": ["ik-parakeet-tdt-0.6b-v3", "ik-whisper-small"],
    },
}

# Speech benchmark (apps/ik_stand/bench.py): the same engine the agent's STT
# uses, unless IK_ENGINE_URL points elsewhere. TIMEOUT covers a cold model
# downloading its weights on first use. Auto titles of samples are rendered in
# TIME_ZONE (the stand's owner works in Moscow time; storage stays UTC).
IK_BENCH = {
    "ENGINE_URL": os.getenv("IK_ENGINE_URL") or os.getenv("WHISPER_BASE_URL", "http://ik-engine:8090/v1"),
    "API_KEY": os.getenv("IK_API_KEY", ""),
    "TIMEOUT": float(os.getenv("IK_BENCH_TIMEOUT", "1800")),
    "MAX_AUDIO_BYTES": 50 * 1024 * 1024,
}
TIME_ZONE = "Europe/Moscow"

# Recordings: transcribe only — no diarization (single speaker dictation),
# no summary, no embeddings on the stand. SUMMARIZE_ENABLED off is what
# GET recordings/capabilities reports, so the UI draws no summary surface
# (IK_SUMMARIES=1 switches it back on). Ownership stays the generator's.
STAPEL_RECORDINGS = {
    **globals().get("STAPEL_RECORDINGS", {}),
    "PIPELINE": ["convert", "transcribe"],
    "SUMMARIZE_ENABLED": os.getenv("IK_SUMMARIES", "").strip().lower() in ("1", "true", "yes", "on"),
}

# Recordings storage: S3 when the stand has one (IK_S3_ENDPOINT_URL), because
# DjangoStorageBackend cannot take a browser upload (no presigned PUT). The
# local stack runs SeaweedFS (docker-compose.local.yml, service `s3`).
if os.getenv("IK_S3_ENDPOINT_URL"):
    STAPEL_RECORDINGS = {
        **STAPEL_RECORDINGS,
        "STORAGE": "stapel_recordings.storage.S3Backend",
        "S3_ENDPOINT_URL": os.environ["IK_S3_ENDPOINT_URL"],
        "S3_PUBLIC_URL": os.getenv("IK_S3_PUBLIC_URL", os.environ["IK_S3_ENDPOINT_URL"]),
        "S3_ACCESS_KEY": os.getenv("IK_S3_ACCESS_KEY", ""),
        "S3_SECRET_KEY": os.getenv("IK_S3_SECRET_KEY", ""),
        "S3_BUCKET": os.getenv("IK_S3_BUCKET", "ik-recordings"),
        "STORAGE_SIGNS_GET_URLS": True,
    }
    # The transcribe stage hands the agent a presigned GET on that host.
    from urllib.parse import urlsplit as _urlsplit

    # A plain-http object store (the local SeaweedFS) is a private host the
    # guarded fetcher refuses; stapel-core honours this list only while the
    # posture stage is prototype and refuses boot (presets.E004) otherwise.
    _s3 = _urlsplit(os.environ["IK_S3_ENDPOINT_URL"])
    # ik-engine reads the audio from inside the compose network; the public
    # address (http://localhost:8333 locally) reaches nothing from there.
    STAPEL_RECORDINGS = {**STAPEL_RECORDINGS, "TRANSCRIBE_AUDIO_URL_ENDPOINT": "internal"}
    if _s3.scheme == "http":
        STAPEL_SECURITY = {
            **globals().get("STAPEL_SECURITY", {}),
            "SAFE_FETCH_PROTOTYPE_HOSTS": [_s3.hostname],
        }

    STAPEL_AGENT = {
        **STAPEL_AGENT,
        "STT_DOWNLOAD_ALLOWED_HOSTS": [_urlsplit(os.environ["IK_S3_ENDPOINT_URL"]).hostname],
    }
