# Involta Keyboard Stand service (svc-ik-stand) — controls.
PYTHON ?= python

.PHONY: controls lint test boot-smoke messages messages-check

controls: lint boot-smoke test

lint:
	$(PYTHON) -m ruff check .

# boot-smoke (R3/§44) — see config/settings/boot_smoke.py's own docstring.
boot-smoke:
	DJANGO_SETTINGS_MODULE=config.settings.boot_smoke $(PYTHON) manage.py check

test:
	$(PYTHON) -m pytest -q
