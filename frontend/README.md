# ik-stand-frontend

Vite + React + TypeScript, scaffolded by `stapel-create-project` (§57 dev/prod
compose + nginx canon).

## Dev

`docker compose -f docker-compose.local.yml up` starts this alongside the
backend and local-nginx — local-nginx routes the reserved backend namespace
(`/ik-stand/`, `/staticfiles/`, `/media/`) to Django and everything else to
this Vite dev server (logs visible via `docker compose logs -f frontend`).

Running `pnpm install && pnpm dev` standalone (no local-nginx) also works —
see `vite.config.ts`'s own dev-server proxy, pointed at `VITE_BACKEND_TARGET`
(env var, compose-network default, override in `.env` for a native backend).

The package manager is pnpm (`packageManager` in package.json). Commit the
`pnpm-lock.yaml` your first install writes: the Dockerfile installs with
`--frozen-lockfile` whenever one is present.

## Prod

`docker compose build frontend-build && docker compose run --rm frontend-build`
(also wired as a normal `docker compose up` dependency) builds this app and
copies `dist/` into the `frontend-dist` volume; the project's nginx then
serves it as static files with an SPA fallback (`try_files ... /index.html`),
same container that already serves `/staticfiles/`, `/media/` and proxies the
backend's own `/ik-stand/` routes — see the project root README and
`service-configs/nginx/nginx.conf`.

## Reserved namespace — do not claim these routes

The backend owns `/ik-stand/*`, `/admin/*`, `/staticfiles/*`, `/media/*` AND
every selected stapel module's own prefix — the full generated list is the
proxy table in `vite.config.ts` (kept in lockstep with nginx; both are
emitted from the project's lib selection). This app's own client-side router
must not define a route under any of those prefixes.
