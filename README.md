# ik-stand — стенд сравнения ASR для Involta Keyboard

Веб-стенд Involta Keyboard (голосовая Android-клавиатура): пакетный прогон матрицы
«модель × параметры × запись», проигрывание аудио, метрики, записи через recordings и
плейграунд. Модели крутит ASR-движок из соседнего репозитория `ik-asr-engine`; стенд
собирает его образ и ходит к нему только по внутренней сети compose.

A Stapel project — Docker Compose, a Django backend (`svc-ik-stand/`, app `apps.ik_stand`)
and a Vite/React frontend (`frontend/`).

## Related repositories

| Repo | Role |
|---|---|
| `ik-asr-engine` | the ASR engine (`ik-engine` service here), benchmark CLI, datasets |
| `ik-android` | the keyboard itself (on-device ASR) |

The engine is built from a sibling checkout: `../ik-asr-engine` by default, or any path
in `IK_ENGINE_DIR` (`.env.local` / `.env`). No submodules.

## Dev — clone and go

```bash
git clone <ik-asr-engine repo> ik-asr-engine
git clone <this repo> ik-stand && cd ik-stand
make env-local     # .env.local (git-ignored) from .env.local.example, fresh dev secrets
docker compose -f docker-compose.local.yml --env-file .env.local up -d   # project ik-stand-local
```

Then open `http://localhost:${HTTP_PORT}` (8080 by default); the benchmark page is
`/benchmark`, the dev superuser is admin/admin. `.env.local` is never committed: it is
generated from `.env.local.example`, whose secrets are `__generate__` placeholders, and it
carries only recognizable dev markers (see AGENTS.md §4b). The engine has no host port
and no nginx route; first use of a model downloads its weights into the `ik-models-local`
volume.

Local-nginx routes the reserved backend namespace (`/ik-stand/`, `/staticfiles/`, `/media/`, plus each installed lib's own `/<mod>/api|swagger|schema.json|admin` — never its bare root, which stays free for a frontend page of the same name; see `reserved-paths.json`) to Django and everything else to the Vite dev server (hot reload; logs via `docker compose -f docker-compose.local.yml logs -f frontend`). If auth is installed, OTP codes are logged, not sent — see the backend's own log.

## Prod / stage

```bash
deploy/deploy.sh <env-file>   # refuses a dev/default env — see deploy/check-env.sh
```

Deploy ONLY via `deploy/deploy.sh [env-file]` — it hard-refuses a default/dev env (`.env.local`, placeholder secrets, `DEBUG=true`, mock providers; see `deploy/check-env.sh`), and AFTER `up` it refuses to accept a deployment that is not in the state it claims: nothing restarting beyond the baseline it took before `up`, nothing unhealthy, nothing dead, and no service running behind its own migrations (`deploy/verify-stand-state.sh`, then `deploy/smoke-services.sh`). Each service boots through `scripts/bootstrap_lib.sh`, whose steps are classified `require`/`optional` and whose closer asserts the schema is at head — `scripts/verify_boot_contract.sh` (a pre-commit hook) keeps the next service from being written without it. Generate a real env per stand (`.env.example` is the shape). nginx serves the built frontend (populated by the one-shot `frontend-build` service) as static files with an SPA fallback, and proxies `/ik-stand/` (api/admin/health), `/staticfiles/` and `/media/` to Django — see `service-configs/nginx/nginx.conf`.

## Checks

Install the pre-commit hooks once:

```bash
pip install pre-commit
pre-commit install
```

Every commit then runs `stapel-verify .` (backend — see `AGENTS.md` for the
full rule list) and `npx eslint .` in `frontend/` (`@stapel/eslint-plugin`'s
flat config — no raw colours/fetch/storage, typed events, i18n-key
existence), plus the regenerator/drift gates: `stapel-config-manifest .
--check` (CONFIG.MD), `stapel-reserved-paths . --check`
(reserved-paths.json), `stapel-docs . --check` (bilingual
`docs/api.en.md`/`api.ru.md`), `stapel-gen-client . --check`
(`frontend/src/api/generated-override/` — a no-op unless this project has
actually overridden a stapel default; see AGENTS.md §6) and `npm run
gen:tokens:check` in `frontend/` (`frontend/src/stapel-tokens/` — the §68
neutral colour-role dictionary compiled from `frontend/stapel.theme.json`
by `@stapel/tokens`' own `stapel-tokens` bin, never a vendored generator).
Run the full suite on demand with `pre-commit run --all-files`; a drifted
gate's fix is always the same command without `--check`, reviewed and
committed.
