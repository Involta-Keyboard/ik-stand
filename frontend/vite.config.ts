/// <reference types="vitest/config" />
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

/**
 * Dev-canon (§57 owner directive): the PRIMARY dev path is
 * docker-compose.local.yml's local-nginx, which already splits traffic between
 * this server and the Django backend (reserved namespace: /ik-stand/,
 * /staticfiles/, /media/, plus each lib's own /<mod>/api|swagger|schema.json|
 * admin (never its bare root — see reserved-paths.json and the project's
 * AGENTS.md §5). The proxy
 * config below is a FALLBACK for running `npm run dev` standalone, without
 * local-nginx in front — e.g. hitting a dockerized backend from a natively
 * run Vite. Either way the backend target is an ENV VAR with a
 * compose-network default, never a hardcoded host: set VITE_BACKEND_TARGET
 * in this dir's .env to override (e.g. to http://localhost:8000 for a
 * fully native backend run).
 */
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const backendTarget =
    env.VITE_BACKEND_TARGET || "http://svc-ik-stand:8000";

  return {
    plugins: [react()],
    test: {
      // One react-router instance for the app's modules and the shell's: an
      // externalized dependency and an inlined one are two module instances,
      // and a router context does not cross between them.
      server: { deps: { inline: [/@stapel\//, /react-router/] } },
    },
    server: {
      host: true,
      port: 5173,
      strictPort: true,
      proxy: {
        // GENERATED from the project's actual lib selection (STAPEL_LIBS
        // url_prefixes + service slug + admin + static/media) — adding a
        // stapel lib to the project regenerates its rule by construction.
        "/ik-stand/": { target: backendTarget, changeOrigin: true },
        "/admin/": { target: backendTarget, changeOrigin: true },
        "/auth/api/": { target: backendTarget, changeOrigin: true },
        "/auth/swagger/": { target: backendTarget, changeOrigin: true },
        "/auth/schema.json": { target: backendTarget, changeOrigin: true },
        "/auth/admin/": { target: backendTarget, changeOrigin: true },
        "/cdn/api/": { target: backendTarget, changeOrigin: true },
        "/cdn/swagger/": { target: backendTarget, changeOrigin: true },
        "/cdn/schema.json": { target: backendTarget, changeOrigin: true },
        "/cdn/admin/": { target: backendTarget, changeOrigin: true },
        "/agent/api/": { target: backendTarget, changeOrigin: true },
        "/agent/swagger/": { target: backendTarget, changeOrigin: true },
        "/agent/schema.json": { target: backendTarget, changeOrigin: true },
        "/agent/admin/": { target: backendTarget, changeOrigin: true },
        "/docs/api/": { target: backendTarget, changeOrigin: true },
        "/docs/swagger/": { target: backendTarget, changeOrigin: true },
        "/docs/schema.json": { target: backendTarget, changeOrigin: true },
        "/docs/admin/": { target: backendTarget, changeOrigin: true },
        "/recordings/api/": { target: backendTarget, changeOrigin: true },
        "/recordings/swagger/": { target: backendTarget, changeOrigin: true },
        "/recordings/schema.json": { target: backendTarget, changeOrigin: true },
        "/recordings/admin/": { target: backendTarget, changeOrigin: true },
        "/ws/docs/": { target: backendTarget, changeOrigin: true, ws: true },
        "/staticfiles/": { target: backendTarget, changeOrigin: true },
        "/media/": { target: backendTarget, changeOrigin: true },
      },
    },
  };
});
