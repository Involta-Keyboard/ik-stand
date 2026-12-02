FROM node:22-alpine AS build
WORKDIR /app
RUN npm install -g pnpm@11.9.0
COPY package.json pnpm-workspace.yaml pnpm-lock.yaml* ./
RUN if [ -f pnpm-lock.yaml ]; then pnpm install --frozen-lockfile; else pnpm install; fi
COPY . .
RUN pnpm build

# Prod canon (§57): `docker compose run --rm frontend-build` (or the one-shot
# service in docker-compose.yml) publishes dist/ into whatever is mounted at
# /output — the frontend-dist volume the main nginx mounts read-only.
FROM build AS export
COPY frontend-publish.sh /usr/local/bin/frontend-publish
RUN chmod +x /usr/local/bin/frontend-publish
CMD ["/usr/local/bin/frontend-publish"]
