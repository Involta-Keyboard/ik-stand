/**
 * GENERATED — what a visitor sees at an address no route matches, and when a
 * route fails to render. The router's own fallback is a developer error
 * screen; these are the product's. The technical detail (the unmatched path,
 * the error message) is shown in dev builds only.
 */
import type { ReactElement } from "react";
import { Link, isRouteErrorResponse, useLocation, useRouteError } from "react-router";
import { Result, Typography } from "antd";
import { useT } from "@stapel/core";
import { STOREFRONT_I18N_KEYS } from "./i18n/keys.js";

function DevDetail({ text }: { readonly text: string }): ReactElement | null {
  if (!import.meta.env.DEV || text.length === 0) return null;
  return (
    <Typography.Text type="secondary" code data-testid="route-dev-detail">
      {text}
    </Typography.Text>
  );
}

export function NotFoundPage(): ReactElement {
  const t = useT();
  const location = useLocation();
  return (
    <main data-testid="not-found">
      <Result
        status="404"
        title={t(STOREFRONT_I18N_KEYS.notfoundTitle)}
        subTitle={t(STOREFRONT_I18N_KEYS.notfoundBody)}
        extra={<Link to="/">{t(STOREFRONT_I18N_KEYS.notfoundHome)}</Link>}
      >
        <DevDetail text={location.pathname} />
      </Result>
    </main>
  );
}

/** The router's `errorElement`: a 404 response reads as not-found, anything
 * else as a page that could not be shown. */
export function RouteErrorPage(): ReactElement {
  const t = useT();
  const error = useRouteError();
  if (isRouteErrorResponse(error) && error.status === 404) {
    return <NotFoundPage />;
  }
  const detail = isRouteErrorResponse(error)
    ? `${error.status} ${error.statusText}`
    : error instanceof Error
      ? error.message
      : String(error ?? "");
  return (
    <main data-testid="route-error">
      <Result
        status="error"
        title={t(STOREFRONT_I18N_KEYS.routeerrorTitle)}
        subTitle={t(STOREFRONT_I18N_KEYS.routeerrorBody)}
        extra={<Link to="/">{t(STOREFRONT_I18N_KEYS.notfoundHome)}</Link>}
      >
        <DevDetail text={detail} />
      </Result>
    </main>
  );
}
