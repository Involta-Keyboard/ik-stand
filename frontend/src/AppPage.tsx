/**
 * GENERATED — mounts one of the project's own pages (src/app.pages.ts) inside
 * the shell, or names the missing binding instead of rendering nothing.
 */
import type { ReactElement } from "react";
import { APP_PAGES } from "./app.pages.js";
import { NavPlaceholder } from "./NavPlaceholder.js";

export function AppPage({ id }: { readonly id: string }): ReactElement {
  const Page = APP_PAGES[id];
  if (Page === undefined) {
    return (
      <NavPlaceholder
        entryId={id}
        component="APP_PAGES entry"
        pkg="src/app.pages.ts"
        missing={["a binding in src/app.pages.ts"]}
      />
    );
  }
  return <Page />;
}
