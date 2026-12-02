import type { ReactElement, ReactNode } from "react";
import { Navigate, useLocation } from "react-router";
import { useActiveSessionStatus } from "@stapel/core";

/**
 * Gates the member area ("/app") on the session's three-state status:
 *  - still restoring (or no session module) -> render nothing, no flash of
 *    a sign-in redirect before the real answer is known;
 *  - signed in -> the screens;
 *  - anyone else -> sign-in, with the way back. A guest session minted by
 *    an anonymous action (add to cart) is "anyone else": it holds no account.
 */
export function ProtectedRoute({ children }: { children: ReactNode }): ReactElement | null {
  const status = useActiveSessionStatus();
  const location = useLocation();

  if (status === null || status === "initializing") return null;
  if (status !== "authenticated") {
    const next = encodeURIComponent(`${location.pathname}${location.search}`);
    return <Navigate to={`/login?next=${next}`} replace />;
  }
  return <>{children}</>;
}
