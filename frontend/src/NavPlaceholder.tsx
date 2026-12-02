/**
 * GENERATED — the page that NAMES an absence instead of impersonating a
 * screen (spec §6.1 item 11).
 *
 * Two absences reach here, and they are different sentences:
 *
 *  - a declared screen whose component needs props only this container can
 *    supply (the cross-pair slots of spec §6.2 — a listing composer needs the
 *    chosen category's feature schema, which lives in another pair). The
 *    generator will not fabricate an empty value for one: an empty feature
 *    schema does not read as "not wired yet", it reads as "this category has
 *    no attributes", which is a lie told with a straight face.
 *  - a nav entry this build has no mount recipe for at all — a pair added a
 *    screen after this generator last learned about it.
 *
 * Both print the entry id, the component and (for the first) the exact prop
 * names, because "wire it up" without saying WHAT is the same as silence.
 */
import type { ReactElement } from "react";
import { Alert, Space, Typography } from "antd";
import { useT } from "@stapel/core";
import { STOREFRONT_I18N_KEYS } from "./i18n/keys.js";

export interface NavPlaceholderProps {
  /** The nav entry id this route came from, e.g. `"listings.compose"`. */
  readonly entryId: string;
  /** The component the entry names, e.g. `"ListingComposerPage"`. */
  readonly component: string;
  /** The package that publishes it. */
  readonly pkg: string;
  /** Props the container has to supply. Empty = no recipe at all. */
  readonly missing?: readonly string[];
}

export function NavPlaceholder(props: NavPlaceholderProps): ReactElement {
  const t = useT();
  const missing = props.missing ?? [];
  return (
    <Alert
      type="info"
      showIcon
      data-testid="nav-placeholder"
      data-stapel-placeholder={props.entryId}
      title={t(STOREFRONT_I18N_KEYS.placeholderTitle)}
      description={
        <Space direction="vertical" size="small">
          <Typography.Paragraph>
            {missing.length > 0
              ? t(STOREFRONT_I18N_KEYS.placeholderBody)
              : t(STOREFRONT_I18N_KEYS.placeholderUnknown)}
          </Typography.Paragraph>
          <Typography.Text type="secondary">
            {t(STOREFRONT_I18N_KEYS.placeholderEntry)}
            {": "}
            <Typography.Text code>{props.entryId}</Typography.Text>
          </Typography.Text>
          <Typography.Text type="secondary">
            {t(STOREFRONT_I18N_KEYS.placeholderComponent)}
            {": "}
            <Typography.Text code>
              {props.component}
              {" \u2190 "}
              {props.pkg}
            </Typography.Text>
          </Typography.Text>
          {missing.length > 0 ? (
            <Typography.Text type="secondary">
              {t(STOREFRONT_I18N_KEYS.placeholderMissing)}
              {": "}
              <Typography.Text code>{missing.join(", ")}</Typography.Text>
            </Typography.Text>
          ) : null}
        </Space>
      }
    />
  );
}

/**
 * The other honest empty: the address itself did not parse. A `/l/:id` whose
 * `:id` is not a number has no record behind it, and rendering the pane with
 * `NaN` would ask the backend about nothing and show the answer as if it were
 * about something.
 */
export function RouteParamProblem(props: { readonly param: string }): ReactElement {
  const t = useT();
  return (
    <Alert
      type="warning"
      showIcon
      data-testid="route-param-problem"
      title={t(STOREFRONT_I18N_KEYS.routeInvalidTitle)}
      description={
        <Typography.Text type="secondary">
          {t(STOREFRONT_I18N_KEYS.routeInvalidBody)}
          {" "}
          <Typography.Text code>{props.param}</Typography.Text>
        </Typography.Text>
      }
    />
  );
}
