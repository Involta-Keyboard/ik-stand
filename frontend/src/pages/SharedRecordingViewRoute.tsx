/**
 * GENERATED — route binding for `share.view`.
 * See _frontend_templates.render_nav_page_wrapper_tsx for why this
 * file exists instead of the component being mounted directly.
 */
import type { ReactElement } from "react";
import { useParams } from "react-router";
import { SharedRecordingView } from "@stapel/recordings-react/default";
import { RouteParamProblem } from "../NavPlaceholder.js";

export function SharedRecordingViewRoute(): ReactElement {
  const params = useParams();
  const rawLinkToken = params.linkToken;
  const linkToken = rawLinkToken;
  if (linkToken === undefined || linkToken.length === 0) {
    return <RouteParamProblem param="linkToken" />;
  }
  return <SharedRecordingView linkToken={linkToken} />;
}
