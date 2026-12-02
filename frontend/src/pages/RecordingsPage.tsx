/**
 * GENERATED — recordings, with upload.
 *
 * No workspaces: recordings belong to their owner
 * (STAPEL_RECORDINGS["OWNERSHIP"] = "user"), so the uploader names none.
 */
import type { ReactElement } from "react";
import { useNavigate } from "react-router";
import { RecordingUploader, RecordingsList } from "@stapel/recordings-react/default";

export function RecordingsPage(): ReactElement {
  const navigate = useNavigate();
  return (
    <>
      <RecordingUploader
        onFinalized={(recording) => navigate(recording.id)}
      />
      {/* The uploader above IS the create action; the empty state keeps its hint. */}
      <RecordingsList onOpen={(recording) => navigate(recording.id)} renderCreateAction={false} />
    </>
  );
}
