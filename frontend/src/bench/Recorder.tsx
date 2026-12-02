/**
 * Dictation in the browser: record, stop, listen, record again. Hands the
 * recorded clip (webm/opus where the browser can, its own default otherwise)
 * up as a File; the server converts it to WAV 16 kHz mono.
 */
import { useEffect, useRef, useState } from "react";
import type { ReactElement } from "react";
import { Button, Space, Typography } from "antd";
import { useT } from "@stapel/core";
import { cssVar } from "@stapel/tokens";

const K = {
  record: "bench.sample.record",
  stop: "bench.sample.stop",
  rerecord: "bench.sample.rerecord",
  recording: "bench.sample.recording",
  denied: "bench.sample.mic_denied",
} as const;

const PREFERRED_TYPES = ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/mp4", "audio/webm"];

function pickMimeType(): string | undefined {
  if (typeof MediaRecorder === "undefined") return undefined;
  return PREFERRED_TYPES.find((t) => MediaRecorder.isTypeSupported(t));
}

function extensionFor(type: string): string {
  if (type.includes("ogg")) return "ogg";
  if (type.includes("mp4")) return "m4a";
  return "webm";
}

function clock(ms: number): string {
  const s = Math.floor(ms / 1000);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export function Recorder(props: { onRecorded: (file: File | null) => void; disabled?: boolean }): ReactElement {
  const t = useT();
  const { onRecorded } = props;
  const [state, setState] = useState<"idle" | "recording" | "recorded">("idle");
  const [elapsed, setElapsed] = useState(0);
  const [url, setUrl] = useState<string | null>(null);
  const [denied, setDenied] = useState(false);
  const recorder = useRef<MediaRecorder | null>(null);
  const started = useRef(0);

  useEffect(() => {
    if (state !== "recording") return undefined;
    const id = window.setInterval(() => setElapsed(Date.now() - started.current), 250);
    return () => window.clearInterval(id);
  }, [state]);

  useEffect(() => () => {
    if (url !== null) URL.revokeObjectURL(url);
  }, [url]);

  useEffect(() => () => {
    recorder.current?.stream.getTracks().forEach((tr) => tr.stop());
  }, []);

  const start = async (): Promise<void> => {
    setDenied(false);
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      setDenied(true);
      return;
    }
    const mimeType = pickMimeType();
    const rec = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    const chunks: Blob[] = [];
    rec.ondataavailable = (e) => {
      if (e.data.size > 0) chunks.push(e.data);
    };
    rec.onstop = () => {
      stream.getTracks().forEach((tr) => tr.stop());
      const type = rec.mimeType || mimeType || "audio/webm";
      const blob = new Blob(chunks, { type });
      const stamp = new Date().toISOString().replace(/[:.]/g, "-");
      onRecorded(new File([blob], `dictation-${stamp}.${extensionFor(type)}`, { type }));
      setUrl(URL.createObjectURL(blob));
      setState("recorded");
    };
    recorder.current = rec;
    if (url !== null) setUrl(null);
    onRecorded(null);
    started.current = Date.now();
    setElapsed(0);
    rec.start(250);
    setState("recording");
  };

  const stop = (): void => {
    setElapsed(Date.now() - started.current);
    recorder.current?.stop();
  };

  return (
    <Space direction="vertical" data-testid="bench-recorder">
      <Space wrap>
        {state === "recording" ? (
          <Button
            danger
            data-testid="bench-record-stop"
            data-analytics="none"
            data-analytics-reason="internal benchmark tool of the stand, not a product funnel"
            onClick={stop}
          >
            {t(K.stop)}
          </Button>
        ) : (
          <Button
            disabled={props.disabled}
            data-testid="bench-record-start"
            data-analytics="none"
            data-analytics-reason="internal benchmark tool of the stand, not a product funnel"
            onClick={() => void start()}
          >
            {state === "recorded" ? t(K.rerecord) : t(K.record)}
          </Button>
        )}
        {state === "recording" ? (
          <Typography.Text style={{ color: cssVar("error") }} data-testid="bench-record-timer">
            {t(K.recording)} {clock(elapsed)}
          </Typography.Text>
        ) : state === "recorded" ? (
          <Typography.Text type="secondary" data-testid="bench-record-timer">
            {clock(elapsed)}
          </Typography.Text>
        ) : null}
      </Space>
      {state === "recorded" && url !== null ? (
        <audio controls src={url} data-testid="bench-record-playback" />
      ) : null}
      {denied ? <Typography.Text type="danger">{t(K.denied)}</Typography.Text> : null}
    </Space>
  );
}
