/**
 * GENERATED at scaffold time, then yours — the admin.root index.
 * It is built from the app's resolved navigation (src/nav.generated.ts), so
 * every link here is a destination the menu also offers. Replace it with
 * richer content whenever you like; keep the root data-testid and the h1.
 */
import type { ReactElement } from "react";
import { Card, Empty, Flex, Typography } from "antd";
import { Link } from "react-router";
import { useT } from "@stapel/core";
import { RESOLVED_NAV_MEMBER } from "./nav.generated.js";
import { STOREFRONT_I18N_KEYS } from "./i18n/keys.js";


export function AdminSection(): ReactElement {
  const t = useT();
  const nav = RESOLVED_NAV_MEMBER;
  const destinations =
    nav.find((entry) => entry.id === "admin.root")?.children ?? [];
  return (
    <Flex vertical gap="large" data-testid="admin-home">
      <div>
        <Typography.Title level={1}>{t(STOREFRONT_I18N_KEYS.adminTitle)}</Typography.Title>
      </div>
      {destinations.length === 0 ? (
        <Empty
          description={t(STOREFRONT_I18N_KEYS.adminBody)}
          data-testid="admin-home-empty"
        >
        </Empty>
      ) : (
        <Flex wrap gap="middle" data-testid="admin-home-destinations">
          {destinations.map((entry) => (
            <Link key={entry.id} to={entry.linkPath} data-testid={`destination-${entry.id}`}>
              <Card hoverable size="small">
                {t(entry.labelKey)}
              </Card>
            </Link>
          ))}
        </Flex>
      )}
    </Flex>
  );
}
