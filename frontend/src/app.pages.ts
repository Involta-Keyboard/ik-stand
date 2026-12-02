/**
 * The project's own pages — written once by the scaffold, then yours.
 *
 * Each screen you add is three lines in three files:
 *   1. an entry in stapel.app-nav.json (project root): its id (`app.<screen>`),
 *      label key, icon, path, where it sits (top or under a parent such as
 *      `account.root`), who sees it (`surface`), and `via` when it is reached
 *      from another screen rather than from the menu;
 *   2. a binding here: the id -> the page component;
 *   3. its label text in src/app.labels.json: {"en": {"<labelKey>": "Parts"}}.
 * Then run `make nav-regenerate` at the project root: the page is mounted
 * inside the shell and placed in the navigation. A page renders its content
 * only — no own header, navigation or full-viewport frame.
 *
 * A component bound here can also fill the header's search slot: set
 * `navigation.slots.search` to its id ("app.search_box") in
 * stapel.composition.json and regenerate.
 */
import type { ComponentType } from "react";
import { BenchmarkPage } from "./pages/BenchmarkPage";

export const APP_PAGES: Readonly<Record<string, ComponentType>> = {
  "app.benchmark": BenchmarkPage,
};
