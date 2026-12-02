// @vitest-environment jsdom
/**
 * GENERATED — the shell gates.
 *  G1: every route renders inside the shell layout route (`stapel-shell`),
 *      except the full-screen routes `navigation.resolved.bare` lists.
 *  An anonymous visitor at `/` sees the shell and a sign-in entry.
 */
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { RouteObject } from "react-router";
import composition from "../../stapel.composition.json";
import { router } from "../routes.js";

const bare: readonly string[] = composition.navigation.resolved.bare;

function outsideShell(routes: readonly RouteObject[], inShell: boolean, out: string[]): string[] {
  for (const route of routes) {
    const here = inShell || route.id === "stapel-shell";
    const leaf = (route.children ?? []).length === 0;
    if (leaf && (route.path !== undefined || route.index === true) && !here) {
      out.push(route.path ?? "(index)");
    }
    outsideShell(route.children ?? [], here, out);
  }
  return out;
}

describe("shell layout", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("mounts every route inside the shell layout route", () => {
    expect(outsideShell(router.routes, false, []).filter((path) => !bare.includes(path))).toEqual([]);
  });

  it("renders the shell and a sign-in entry for an anonymous visitor at /", async () => {
    (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    vi.stubGlobal(
      "matchMedia",
      (query: string) => ({
        matches: false,
        media: query,
        onchange: null,
        addListener: () => undefined,
        removeListener: () => undefined,
        addEventListener: () => undefined,
        removeEventListener: () => undefined,
        dispatchEvent: () => false,
      })
    );
    class Observer {
      observe(): void {}
      unobserve(): void {}
      disconnect(): void {}
      takeRecords(): [] {
        return [];
      }
    }
    vi.stubGlobal("ResizeObserver", Observer);
    vi.stubGlobal("IntersectionObserver", Observer);
    vi.stubGlobal("scrollTo", () => undefined);
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response("{}", { status: 401, headers: { "Content-Type": "application/json" } }))
    );
    const { createMemoryRouter, RouterProvider } = await import("react-router");
    const { routes } = await import("../routes.js");
    const { ModulesProvider } = await import("../modules.js");
    const container = document.createElement("div");
    document.body.append(container);
    const root = createRoot(container);
    await act(async () => {
      root.render(
      <ModulesProvider>
        <RouterProvider router={createMemoryRouter(routes, { initialEntries: ["/"] })} />
      </ModulesProvider>
      );
    });
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 50));
    });
    expect(container.querySelector('[data-testid="app-shell"]')).not.toBeNull();
    expect(container.querySelector('a[href="/login"]')).not.toBeNull();
    await act(async () => {
      root.unmount();
    });
    container.remove();
  });
});
