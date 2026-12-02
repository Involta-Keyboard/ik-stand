/**
 * GENERATED — route binding for `recordings.detail`.
 * See _frontend_templates.render_nav_page_wrapper_tsx for why this
 * file exists instead of the component being mounted directly.
 */
import type { ReactElement } from "react";
import { useParams } from "react-router";
import { RecordingDetailPane } from "@stapel/recordings-react/default";
import { RouteParamProblem } from "../NavPlaceholder.js";

export function RecordingDetailPaneRoute(): ReactElement {
  const params = useParams();
  const rawRecordingId = params.recordingId;
  const recordingId = rawRecordingId;
  if (recordingId === undefined || recordingId.length === 0) {
    return <RouteParamProblem param="recordingId" />;
  }
  return <RecordingDetailPane recordingId={recordingId} />;
}
