/**
 * GENERATED — the shell's slot contents for this composition
 * (stapel.composition.json). Each embed is declared by its own pair
 * under `embeds` in its nav manifest; change the selection with
 * --modules / --shell / --slot and re-scaffold rather than editing here.
 */
import type { ReactElement } from "react";
import { AccountMenu } from "@stapel/auth-react/default";

/** The `topbar.end` slot. */
export function TopbarEnd(): ReactElement {
  return (
    <>
      <span data-testid="embed-auth.account_menu">
        <AccountMenu />
      </span>
    </>
  );
}
