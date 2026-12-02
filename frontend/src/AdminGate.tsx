import type { ReactElement, ReactNode } from "react";
import { useT } from "@stapel/core";
import { cssVar } from "@stapel/tokens";
import { useAuthSessionState } from "@stapel/auth-react";
import { STOREFRONT_I18N_KEYS } from "./i18n/keys.js";

/**
 * GENERATED — staff gate for the admin section (`/app/admin/...`).
 * Inside "/app", so a settled member is already established; the remaining
 * question is whether this member operates the product.
 */
export function AdminGate({ children }: { children: ReactNode }): ReactElement {
  const { user } = useAuthSessionState();
  const t = useT();
  if (user?.is_staff === true) return <>{children}</>;
  return (
    <section
      style={{
        padding: "2rem",
        background: cssVar("surface"),
        color: cssVar("text"),
      }}
      data-testid="admin-gate-refusal"
    >
      <h1 style={{ margin: 0 }}>{t(STOREFRONT_I18N_KEYS.adminRefusedTitle)}</h1>
      <p style={{ color: cssVar("text-muted"), maxWidth: "32rem" }}>
        {t(STOREFRONT_I18N_KEYS.adminRefusedBody)}
      </p>
    </section>
  );
}
