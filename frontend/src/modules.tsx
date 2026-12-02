/**
 * GENERATED — do not hand-edit the provider nesting below. This file
 * is the data-driven registry of this project's selected
 * @stapel/<module>-react pairs (stapel-create-project's
 * FRONTEND_REACT_LIBS, filtered to --modules). Add or drop a pair by
 * changing the project's module selection and re-scaffolding — never
 * by editing this file's shape.
 */
import type { ReactElement, ReactNode } from "react";
import { createI18n, createStapelQueryClient, MandateProvider, StapelProvider } from "@stapel/core";
import { registerStorefrontI18n } from "./i18n/keys.js";
import { registerAppLabels } from "./app.labels.generated.js";
import { registerShellI18n } from "@stapel/shell-react";
import { ConfigProvider } from "antd";
import { toAntdThemeConfig } from "@stapel/tokens-antd";
import { createAuthRuntime, AuthProvider, registerAuthI18n } from "@stapel/auth-react";
import { AuthPanel } from "@stapel/auth-react/default";
import { createCdnRuntime, CdnProvider, registerCdnI18n } from "@stapel/cdn-react";
import { createRecordingsRuntime, RecordingsProvider, registerRecordingsI18n } from "@stapel/recordings-react";
import { useStorefrontMandateSource } from "./mandateSource.js";

const query = createStapelQueryClient({ cacheVersion: "0.0.0" });
const i18n = createI18n({ locale: "en" });

const authRuntime = createAuthRuntime({ baseUrl: "/auth/api/v1/" });
registerAuthI18n(i18n);
const cdnRuntime = createCdnRuntime({ baseUrl: "/cdn/api/v1/" });
registerCdnI18n(i18n);
const recordingsRuntime = createRecordingsRuntime({ baseUrl: "/recordings/api/v1/" });
registerRecordingsI18n(i18n);
registerShellI18n(i18n);
registerStorefrontI18n(i18n, "en");
registerAppLabels(i18n);
i18n.registerBundle("en", {
  "shell.nav.admin": "Admin"
});

export const INSTALLED_REACT_MODULES = ["auth", "cdn", "recordings"] as const;

/**
 * One shared `<StapelProvider>` (core config + query + i18n) plus one
 * `<XProvider>` per selected pair, nested — the "Wire the app once"
 * composition every pair's own README documents, generated once per
 * module selection instead of hand-edited per pair.
 */
export function ModulesProvider({ children }: { children: ReactNode }): ReactElement {
  return (
    <StapelProvider
      client={authRuntime.client}
      clients={{
        cdn: cdnRuntime.client,
        recordings: recordingsRuntime.client,
      }}
      queryRuntime={query}
      i18n={i18n}
    >
      <AuthProvider runtime={authRuntime}>
        <CdnProvider runtime={cdnRuntime}>
          <RecordingsProvider runtime={recordingsRuntime}>
            <MandateGateway>{children}</MandateGateway>
          </RecordingsProvider>
        </CdnProvider>
      </AuthProvider>
    </StapelProvider>
  );
}

/** The mandate seam, inside every provider: it reads the session
 * manager the auth runtime registers. */
function MandateGateway({ children }: { children: ReactNode }): ReactElement {
  const source = useStorefrontMandateSource();
  return <MandateProvider source={source}>{children}</MandateProvider>;
}

/**
 * Mounts every selected pair's zero-required-prop `/default` top-level
 * component (none guessed into existence — see this file's own module
 * docstring for exactly which pairs qualify and why). Must render below
 * `<ModulesProvider>` (needs each pair's runtime + core's i18n).
 */
export function ModulesPanel(): ReactElement | null {
  return (
    <ConfigProvider theme={toAntdThemeConfig("light")}>
      <AuthPanel />
    </ConfigProvider>
  );
}
