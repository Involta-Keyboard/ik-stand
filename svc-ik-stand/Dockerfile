FROM python:3.12-slim-trixie AS vips-builder
RUN apt-get update && apt-get install -y --no-install-recommends build-essential libvips-dev pkg-config && rm -rf /var/lib/apt/lists/*
RUN pip wheel --no-cache-dir --wheel-dir /wheels pyvips==3.1.1

FROM python:3.12-slim-trixie
WORKDIR /app
# libvips42t64 + the libheif codec plugins: the decoders behind
# STAPEL_CDN["ALLOWED_IMAGE_EXTENSIONS"]. No compiler and no headers here —
# pyvips arrives precompiled from vips-builder above via --find-links.
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-client libvips42t64 libheif-plugin-libde265 libheif-plugin-dav1d ffmpeg && rm -rf /var/lib/apt/lists/*
COPY --from=vips-builder /wheels /wheels
COPY svc-ik-stand/requirements.txt .
RUN pip install --no-cache-dir --find-links=/wheels -r requirements.txt && rm -rf /wheels
# The bootstrap step runner (require/optional/bootstrap_done) — bootstrap.sh
# sources it from here.
COPY scripts/bootstrap_lib.sh /usr/local/lib/stapel-bootstrap.sh
# Stapel libraries, stapel_core included, install from PyPI
# (requirements.txt); no vendored checkout.
COPY svc-ik-stand .
ENV DJANGO_SETTINGS_MODULE=config.settings.prod
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000"]
