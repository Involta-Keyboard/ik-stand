/**
 * GENERATED — this container's `MandateSource` (@stapel/core's mandate seam).
 *
 * The whole derivation, and every branch named:
 *
 *   session still bootstrapping  -> `mandateAsking()`      a WAIT
 *   signed in                    -> `mandateResolved("member")`
 *   no session / signed out      -> `mandateResolved("anonymous")`
 *   nobody tracks sessions here  -> `mandateUnavailable(...)`  an OUTAGE
 *
 * ── Why "guest" is never produced, said out loud ──────────────────────────
 *
 * `MandatePrincipal` has three values and this source emits two.
 * `"guest"` means "signed in, and holds no mandate" — a real and easy-to-miss
 * state in a tenant product, where membership is a thing you can lack. A
 * storefront has no mandate to lack: anyone signed in IS a member of the one
 * thing there is to be a member of. Emitting `"guest"` here would invent a
 * refusal nobody wrote. It is written down rather than silently omitted
 * because a reader has to be able to tell "impossible here" from "forgotten".
 * Every CONSUMER still handles it — `matchMandate`'s five arms are required —
 * and `MemberGate` sends it down the anonymous path with that reason
 * recorded.
 *
 * ── The outage arm is not paranoia ────────────────────────────────────────
 *
 * `useActiveSessionStatus()` answers `null` when no session-owning module has
 * registered a manager — a wiring fault, or an auth pair that failed to load.
 * Folding that into `"anonymous"` would render "we could not ask" as "you may
 * not", which is the exact substitution the mandate axis exists to prevent.
 */
import { mandateAsking, mandateResolved, mandateUnavailable } from "@stapel/core";
import { StapelApiError, useActiveSessionStatus } from "@stapel/core";
import type { MandateSource } from "@stapel/core";

/** The outage this container can actually hit: no session manager at all. */
const NO_SESSION_MODULE = new StapelApiError({
  code: "stapel.error.unknown",
  message:
    "No session-owning module has registered a session manager, so this app " +
    "cannot tell whether anyone is signed in. Wire @stapel/auth-react's " +
    "runtime in src/modules.tsx.",
  status: 0,
});

/**
 * The container's mandate source. A hook, because the axis is derived from a
 * store the app subscribes to — the seam takes what a host HAS in hand at
 * render time (`MandateSource.state`), not a function to call at will.
 */
export function useStorefrontMandateSource(): MandateSource {
  const status = useActiveSessionStatus();
  if (status === null) return { state: mandateUnavailable(NO_SESSION_MODULE) };
  if (status === "initializing") return { state: mandateAsking() };
  if (status === "authenticated") return { state: mandateResolved("member") };
  // "anonymous" (a real anonymous user row) and "unauthenticated" (no session
  // at all) open the same doors, which is why the principal has one name for
  // both — see @stapel/core's MandatePrincipal.
  return { state: mandateResolved("anonymous") };
}
