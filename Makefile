# Involta Keyboard Stand — project controls (backend). See frontend/README.md for the
# frontend's own lint/build — not yet wired into these targets (follow-up).
PYTHON ?= python
COMPOSE ?= docker compose -f docker-compose.local.yml --env-file .env.local

.PHONY: controls lint test boot-smoke disk-guard disk-doctor build up down env-local

controls: lint boot-smoke test

lint:
	$(MAKE) -C svc-ik-stand lint PYTHON=$(PYTHON)

boot-smoke:
	$(MAKE) -C svc-ik-stand boot-smoke PYTHON=$(PYTHON)

test:
	$(MAKE) -C svc-ik-stand test PYTHON=$(PYTHON)

# --- Disk lifecycle (stapel-tools `stapel-disk`) ---------------------------
# An image build that runs out of disk does not fail cleanly: it dies mid-layer
# on an opaque ENOSPC and can take the docker daemon's socket down with it, at
# which point every shell tool on the machine starts erroring too. So every
# target that builds an image checks free space FIRST and refuses with a
# number, a threshold and the exact reclaim command.
#
#   make build DISK_MIN_FREE_GB=25   # raise the bar for a heavy build
#   make disk-doctor                 # where the space actually went
#
# `stapel-disk reclaim` is tiered and never blanket-prunes volumes — this
# project's database and media volumes live there. Requires stapel-tools
# (pip install stapel-tools); the guard is skipped, loudly, when it is absent.
DISK_MIN_FREE_GB ?= 15

disk-guard:
	@if command -v stapel-disk >/dev/null 2>&1; then \
		stapel-disk guard --min-free-gb $(DISK_MIN_FREE_GB) --for "$(MAKECMDGOALS)"; \
	else \
		echo "disk-guard: stapel-disk not installed (pip install stapel-tools) — preflight skipped" >&2; \
	fi

disk-doctor:
	stapel-disk doctor

# .env.local (git-ignored) from .env.local.example with fresh dev secrets.
env-local:
	sh scripts/init-env-local.sh

build: disk-guard
	$(COMPOSE) build

up: disk-guard
	$(COMPOSE) up -d

down:
	$(COMPOSE) down

# --- Navigation (stapel-tools `stapel-nav-regenerate`) ---------------------
# Adding a screen: declare it in stapel.app-nav.json, bind it in
# frontend/src/app.pages.ts, label it in frontend/src/app.labels.json, then
# `make nav-regenerate`. It rewrites only the generated route tree, nav data,
# chrome and gates; files the project owns are never touched.
.PHONY: nav-regenerate
nav-regenerate:
	stapel-nav-regenerate .

# --- Smoke of the booted local stack ---------------------------------------
# Health of every service, then a media round trip: a file the backend
# stores must come back through nginx with its content type.
HTTP_PORT ?= $(shell sed -n 's/^HTTP_PORT=//p' .env.local 2>/dev/null | tail -n 1)
.PHONY: smoke-local
smoke-local:
	sh deploy/smoke-services.sh localhost:$(or $(HTTP_PORT),8080)
	COMPOSE="$(COMPOSE)" sh scripts/smoke-media.sh http://localhost:$(or $(HTTP_PORT),8080)

# --- Static UI wiring (stapel-tools ui_wiring; needs frontend/node_modules) ---
# MANIFEST is one JSON file or a directory of them: pages, testids and actions
# per acceptance criterion. Red when a testid is not rendered, an action's
# element has no handler or its request (full path) is issued nowhere, or an
# API path sits outside API_BASE. Last line: UI_WIRING_RESULT <json>.
MANIFEST ?= contracts/ui
API_BASE ?= /ik-stand/api
.PHONY: frontend-wiring
frontend-wiring:
	node scripts/ui-wiring.mjs --frontend frontend --api-base "$(API_BASE)" $(MANIFEST)
