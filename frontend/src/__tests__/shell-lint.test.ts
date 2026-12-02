/**
 * GENERATED — the shell lint: a page renders inside the shell layout, never
 * around it.
 *  - Only src/routes.tsx builds a router and only src/main.tsx mounts one: a
 *    second router (createBrowserRouter, <Routes>, <BrowserRouter>) is a tree
 *    the shell is not the layout of.
 *  - A page module draws content only: no full-viewport frame
 *    (`minHeight: "100vh"`), no own <header> or <nav> landmark — the shell
 *    owns the header and the navigation on every route.
 * What it cannot see: a page mounted correctly but linked from nowhere — the
 * nav gate (nav.test.ts) is that check.
 */
import { describe, expect, it } from "vitest";

const sources = import.meta.glob("../**/*.tsx", {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

const OWN = new Set(["../routes.tsx", "../main.tsx"]);
const ROUTER = /createBrowserRouter|createMemoryRouter|createHashRouter|<BrowserRouter\b|<HashRouter\b|<Routes\b|<RouterProvider\b/;
const FRAME = /min-?[hH]eight:\s*["']?100vh|<header\b|<nav\b/;

function isTest(file: string): boolean {
  return file.startsWith("./") || file.includes("/__tests__/");
}

describe("shell lint", () => {
  it("builds and mounts the router only where the scaffold does", () => {
    const offenders = Object.entries(sources)
      .filter(([file]) => !OWN.has(file) && !isTest(file))
      .filter(([, text]) => ROUTER.test(text))
      .map(([file]) => file);
    expect(offenders).toEqual([]);
  });

  it("keeps every page inside the shell's frame", () => {
    const offenders = Object.entries(sources)
      .filter(([file]) => !isTest(file) && !OWN.has(file))
      .filter(([, text]) => FRAME.test(text))
      .map(([file]) => file);
    expect(offenders).toEqual([]);
  });
});
