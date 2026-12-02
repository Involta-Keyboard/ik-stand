/**
 * GENERATED — the CONTAINER's own i18n copy (spec §6.2 item 9: every pair's
 * catalogue is registered, and the container's bundle goes on last).
 *
 * English only. A pair's chrome copy is library copy and ships translated
 * (`<pkg>/i18n/ru`, `<pkg>/i18n/es`); these sentences are the storefront's
 * own product voice, and a code generator inventing a product's voice in
 * another language is how a stand ends up speaking two dialects.
 * `registerStorefrontI18n` therefore registers this floor into WHATEVER
 * locale the app runs in, so a key always resolves to a sentence — never to a
 * raw key on screen — and the product replaces it with its own copy when it
 * has one.
 *
 * These are also the keys `eslint.config.js` hands `stapel/i18n-key-exists`
 * as `settings.stapel.i18nKeys`: a typo in generated code fails lint here
 * rather than printing itself on a page.
 */
import type { I18nDictionary, I18nEngine } from "@stapel/core";

export const STOREFRONT_I18N_KEYS = {
  landingTitle: "storefront.landing.title",
  landingBody: "storefront.landing.body",
  landingCta: "storefront.landing.cta",
  navAccount: "storefront.nav.account",
  shellNavAdmin: "shell.nav.admin",
  adminTitle: "storefront.admin.title",
  adminBody: "storefront.admin.body",
  homeTitle: "storefront.home.title",
  homeBody: "storefront.home.body",
  homeBrowse: "storefront.home.browse",
  accountTitle: "storefront.account.title",
  accountBody: "storefront.account.body",
  placeholderTitle: "storefront.placeholder.title",
  placeholderBody: "storefront.placeholder.body",
  placeholderUnknown: "storefront.placeholder.unknown",
  placeholderEntry: "storefront.placeholder.entry",
  placeholderComponent: "storefront.placeholder.component",
  placeholderMissing: "storefront.placeholder.missing",
  adminRefusedTitle: "storefront.admin.refused.title",
  adminRefusedBody: "storefront.admin.refused.body",
  gateAsking: "storefront.gate.asking",
  gateUnavailableTitle: "storefront.gate.unavailable.title",
  gateUnavailableBody: "storefront.gate.unavailable.body",
  gateRetry: "storefront.gate.retry",
  composeLocationTitle: "storefront.compose.location.title",
  composeLocationBody: "storefront.compose.location.body",
  routeInvalidTitle: "storefront.route.invalid.title",
  routeInvalidBody: "storefront.route.invalid.body",
  notfoundTitle: "storefront.notfound.title",
  notfoundBody: "storefront.notfound.body",
  notfoundHome: "storefront.notfound.home",
  routeerrorTitle: "storefront.routeerror.title",
  routeerrorBody: "storefront.routeerror.body",
} as const;

export type StorefrontI18nKey =
  (typeof STOREFRONT_I18N_KEYS)[keyof typeof STOREFRONT_I18N_KEYS];

export const STOREFRONT_I18N_BUNDLE_EN: I18nDictionary = {
  "storefront.landing.title": "Involta Keyboard Stand",
  "storefront.landing.body": "",
  "storefront.landing.cta": "Get started",
  "storefront.nav.account": "Account",
  "shell.nav.admin": "Admin",
  "storefront.admin.title": "Admin",
  "storefront.admin.body": "There are no admin screens in this app yet.",
  "storefront.home.title": "Nothing to browse yet",
  "storefront.home.body": "New items appear here as soon as they are published.",
  "storefront.home.browse": "Where to go",
  "storefront.account.title": "Account",
  "storefront.account.body": "Your account has no sections yet.",
  "storefront.placeholder.title": "This screen is declared, not wired",
  "storefront.placeholder.body": "An installed pair declares this screen in its nav manifest, and the generator did not mount it: the component needs props only this container can supply. Wire them and replace this page.",
  "storefront.placeholder.unknown": "This build has no mount recipe for the nav entry below, so it was generated as a named gap rather than as a screen.",
  "storefront.placeholder.entry": "Nav entry",
  "storefront.placeholder.component": "Component",
  "storefront.placeholder.missing": "Props the container must supply",
  "storefront.admin.refused.title": "This section is for staff",
  "storefront.admin.refused.body": "You are signed in, and this part of the app belongs to the people who operate it. Nothing is wrong with your account. It is listed rather than hidden so that asking for access is possible at all.",
  "storefront.gate.asking": "Checking your access",
  "storefront.gate.unavailable.title": "We could not check your access",
  "storefront.gate.unavailable.body": "This is not a refusal \u2014 the answer did not arrive. Nothing about your account has changed.",
  "storefront.gate.retry": "Try again",
  "storefront.compose.location.title": "Where the item is, is still asked as coordinates",
  "storefront.compose.location.body": "This build has no address picker: the geocoder is deployment knowledge (stapel-geo's proxy) and no React pair publishes a field for it yet, so the composer falls back to a raw latitude/longitude pair. Fill the composer's `renderLocationPicker` slot in src/pages/ListingComposePage.tsx and delete this notice.",
  "storefront.route.invalid.title": "This address does not name a record",
  "storefront.route.invalid.body": "The parameter in the address could not be read, so there is nothing to open. Check the link.",
  "storefront.notfound.title": "There is no page at this address",
  "storefront.notfound.body": "The link may be old or mistyped. Nothing was lost on your side.",
  "storefront.notfound.home": "Go to the start page",
  "storefront.routeerror.title": "This page could not be shown",
  "storefront.routeerror.body": "Something went wrong while opening it. Reloading the page or starting again from the start page usually helps.",
};

/** Register the container's own copy. Call LAST, after every pair's. */
export function registerStorefrontI18n(
  engine: I18nEngine,
  locale = "en"
): void {
  engine.registerBundle(locale, STOREFRONT_I18N_BUNDLE_EN);
}
