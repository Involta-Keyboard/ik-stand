/**
 * GENERATED — registers the project's own label texts (src/app.labels.json,
 * which is yours and is never regenerated) with the app's i18n. An own page
 * whose label key that file does not name shows the placeholder below, so a
 * missing label is visible on screen; Studio's strict mode refuses it.
 */
import type { I18nDictionary, I18nEngine } from "@stapel/core";
import labels from "./app.labels.json";

const PLACEHOLDERS: I18nDictionary = {};

export function registerAppLabels(i18n: I18nEngine): void {
  const byLocale = labels as Readonly<Record<string, I18nDictionary>>;
  i18n.registerBundle("en", { ...PLACEHOLDERS, ...(byLocale["en"] ?? {}) });
  for (const [locale, bundle] of Object.entries(byLocale)) {
    if (locale !== "en") i18n.registerBundle(locale, bundle);
  }
}
