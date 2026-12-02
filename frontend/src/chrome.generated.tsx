/**
 * GENERATED — the app's chrome (AppShell, stapel.composition.json `navigation.resolved`).
 *
 * One chrome over every route (src/routes.tsx mounts it as the layout
 * route `stapel-shell`). It decides two things the shell cannot read for
 * itself: who is looking (the session's three-state status — a guest
 * session minted by an anonymous action is a guest here) and what each
 * slot holds for them. Change the composition and regenerate rather than
 * editing this file.
 */
import type { ReactElement } from "react";
import { Button } from "antd";
import { Link } from "react-router";
import { useActiveSessionStatus, useOptionalSite, useT } from "@stapel/core";
import { SHELL_I18N_KEYS } from "@stapel/shell-react";
import { AppShell, SiteBrand } from "@stapel/shell-react/default";
import { useAuthSessionState } from "@stapel/auth-react";
import { RESOLVED_NAV_GUEST, RESOLVED_NAV_MEMBER } from "./nav.generated.js";
import { TopbarEnd } from "./embeds.generated.js";

const TITLE = "Involta Keyboard Stand";
const SIGN_IN_PATH = "/login";

function ShellBrand(): ReactElement {
  // The host-resolved wordmark when a <SiteProvider/> answers, the product's
  // title otherwise: the header never starts empty.
  const site = useOptionalSite();
  if (site?.brand != null) return <SiteBrand />;
  return (
    <Link to="/" data-testid="shell-brand" data-stapel-slot="brand">
      {TITLE}
    </Link>
  );
}

function SignInEntry(): ReactElement {
  // A guest's account entry. "Guest" is the session's own answer: a session
  // minted by an anonymous action (add to cart) is still a guest here.
  const t = useT();
  return (
    <Link to={SIGN_IN_PATH} data-testid="public-shell-sign-in" data-stapel-slot="account">
      <Button type="primary">{t(SHELL_I18N_KEYS.publicSignIn)}</Button>
    </Link>
  );
}

export function AppChrome(): ReactElement {
  const member = useActiveSessionStatus() === "authenticated";
  const { user } = useAuthSessionState();
  return (
    <AppShell
      nav={member ? RESOLVED_NAV_MEMBER : RESOLVED_NAV_GUEST}
      logo={<ShellBrand />}
      staff={user?.is_staff === true}
      slots={member ? { "topbar.end": <TopbarEnd /> } : { "topbar.end": <SignInEntry /> }}
    />
  );
}
