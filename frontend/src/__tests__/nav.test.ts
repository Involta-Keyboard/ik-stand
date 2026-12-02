// @vitest-environment jsdom
/**
 * GENERATED — the nav gate (G2), both directions:
 *  1. every destination the menus offer is a mounted route;
 *  2. every mounted route is reached from the shell — a menu destination, an
 *     embed that opens it, a `via` screen, the home or the sign-in route — or
 *     is a deliberate deep page (an address with a parameter, or hidden on
 *     purpose). `navigation.resolved.reach` in stapel.composition.json says how.
 * A route added to src/routes.tsx by hand is reached by nothing and fails (2):
 * add the page through stapel.app-nav.json + src/app.pages.ts instead.
 */
import { describe, expect, it } from "vitest";
import type { RouteObject } from "react-router";
import type { ResolvedNavEntry } from "@stapel/shell-react";
import composition from "../../stapel.composition.json";
import { NAV_PATHS, RESOLVED_NAV_GUEST, RESOLVED_NAV_MEMBER } from "../nav.generated.js";
import { router } from "../routes.js";

const reach: Record<string, string> = composition.navigation.resolved.reach;

function join(prefix: string, path: string): string {
  if (path.startsWith("/")) return path;
  const base = prefix.replace(/\/$/, "");
  return path === "" ? base || "/" : `${base}/${path}`;
}

function mountedPaths(routes: readonly RouteObject[], prefix = ""): Set<string> {
  const out = new Set<string>();
  for (const route of routes) {
    const here = route.path === undefined ? prefix : join(prefix, route.path);
    if (route.index === true) out.add(prefix || "/");
    else if (route.path !== undefined && route.element !== undefined) out.add(here || "/");
    for (const child of mountedPaths(route.children ?? [], here)) out.add(child);
  }
  return out;
}

function linked(entries: readonly ResolvedNavEntry[]): string[] {
  return entries.flatMap((entry) => [entry.linkPath, ...linked(entry.children ?? [])]);
}

describe("nav gate", () => {
  it("mounts a route for every menu destination", () => {
    const mounted = mountedPaths(router.routes);
    const offered = [...linked(RESOLVED_NAV_MEMBER), ...linked(RESOLVED_NAV_GUEST)];
    expect(offered.filter((path) => !mounted.has(path))).toEqual([]);
  });

  it("reaches every mounted route from the shell or declares it a deep page", () => {
    const mounted = [...mountedPaths(router.routes)].filter((path) => !path.endsWith("*"));
    expect(mounted.filter((path) => reach[path] === undefined)).toEqual([]);
  });

  it("finds every menu reason in the menus it names", () => {
    const offered = new Set([...linked(RESOLVED_NAV_MEMBER), ...linked(RESOLVED_NAV_GUEST)]);
    const menu = Object.entries(reach).filter(([, why]) => why.startsWith("menu:"));
    expect(
      menu.filter(([path, why]) => NAV_PATHS[why.slice(5)] !== path || !offered.has(path))
    ).toEqual([]);
  });
});
