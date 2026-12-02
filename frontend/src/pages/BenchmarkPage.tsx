/**
 * Speech benchmark (spec p.13) as a matrix: rows are samples (dictated in the
 * browser or uploaded, reference optional and editable), columns are
 * configurations (engine model + decode options, with what the engine serves
 * now), each cell the hypothesis with its wrong words marked, WER and latency.
 */
import { useEffect, useMemo, useState } from "react";
import type { ReactElement, ReactNode } from "react";
import {
  App as AntApp,
  Button,
  Card,
  Checkbox,
  Empty,
  Form,
  Input,
  InputNumber,
  Select,
  Space,
  Statistic,
  Switch,
  Table,
  Tabs,
  Tag,
  Tooltip,
  Typography,
  Upload,
} from "antd";
import type { TableColumnsType, UploadFile } from "antd";
import { loadStateFromQuery, loadedRowsOrEmpty, useT } from "@stapel/core";
import { LoadBoundary, SkinConfirm, SkinDialog, SkinTheme } from "@stapel/tokens-antd/skin";
import { cssVar, spacing } from "@stapel/tokens";
import {
  SAMPLE_CATEGORIES,
  SAMPLE_LANGUAGES,
  matrixExportUrl,
  sampleAudioUrl,
  useConfigs,
  useCreateRun,
  useDeleteConfig,
  useDeleteSample,
  useEngineModels,
  useMatrix,
  useRuns,
  useSaveConfig,
  useTranscribeSample,
  useUpdateSample,
  useUploadSample,
} from "../bench/api";
import type {
  BenchConfig,
  BenchMatrix,
  BenchSample,
  CellDecoding,
  ColumnSummary,
  DiffToken,
  MatrixCell,
  SampleCategory,
  SkippedConfig,
  UnavailableReason,
} from "../bench/api";
import { Recorder } from "../bench/Recorder";

const K = {
  title: "bench.title",
  samples: "bench.counter.samples",
  configs: "bench.counter.configs",
  tabMatrix: "bench.tab.matrix",
  tabConfigs: "bench.tab.configs",
  latest: "bench.source.latest",
  runPick: "bench.run.pick",
  runAll: "bench.run.start_all",
  runSkipped: "bench.run.skipped",
  noSamples: "bench.run.no_samples",
  needsConfigs: "bench.run.needs_configs",
  exportCsv: "bench.export.csv",
  exportJson: "bench.export.json",
  pending: "bench.cell.pending",
  failed: "bench.cell.failed",
  noReference: "bench.cell.no_reference",
  stale: "bench.cell.stale",
  notRun: "bench.cell.not_run",
  ms: "bench.cell.ms",
  colSample: "bench.col.sample",
  colConfig: "bench.col.config",
  colModel: "bench.col.model",
  colWer: "bench.col.wer",
  colCer: "bench.col.cer",
  colP50: "bench.col.p50",
  colTitle: "bench.col.title",
  colCategory: "bench.col.category",
  colLanguage: "bench.col.language",
  colActive: "bench.col.active",
  colParams: "bench.col.params",
  colEngine: "bench.col.engine",
  colLicense: "bench.col.license",
  sumRow: "bench.summary.row",
  sumSamples: "bench.summary.samples",
  sumNoRef: "bench.summary.no_reference",
  sumStale: "bench.summary.stale",
  sumFailed: "bench.summary.failed",
  sampleAdd: "bench.sample.add",
  sampleAudio: "bench.sample.audio",
  sampleUpload: "bench.sample.upload",
  sampleOr: "bench.sample.or",
  needsAudio: "bench.sample.needs_audio",
  titlePlaceholder: "bench.sample.title_placeholder",
  refPlaceholder: "bench.sample.reference_placeholder",
  transcribeNow: "bench.sample.transcribe_now",
  transcribe: "bench.sample.transcribe",
  refEdit: "bench.sample.reference_edit",
  refNone: "bench.sample.reference_none",
  refHint: "bench.sample.reference_hint",
  added: "bench.sample.added",
  saveError: "bench.sample.error",
  reference: "bench.reference",
  sampleEntities: "bench.sample.entities",
  sampleEntitiesHint: "bench.sample.entities_hint",
  sampleDelete: "bench.sample.delete",
  configAdd: "bench.config.add",
  configName: "bench.config.name",
  configLanguage: "bench.config.language",
  configBeam: "bench.config.beam",
  configDecoding: "bench.config.decoding",
  configPrompt: "bench.config.prompt",
  configHotwords: "bench.config.hotwords",
  configDelete: "bench.config.delete",
  available: "bench.config.available",
  unavailable: "bench.config.unavailable",
  unknown: "bench.config.unknown",
  save: "bench.save",
  cancel: "bench.cancel",
  deleteQuestion: "bench.sample.delete_question",
  deleteYes: "bench.sample.delete_yes",
  normalization: "bench.normalization",
} as const;

const REASON_KEYS: Record<Exclude<UnavailableReason, "">, string> = {
  engine_unreachable: "bench.reason.engine_unreachable",
  model_not_served: "bench.reason.model_not_served",
  model_error: "bench.reason.model_error",
  param_not_accepted: "bench.reason.param_not_accepted",
  capability_missing: "bench.reason.capability_missing",
};

const CELL_WIDTH = spacing[8] * 5;
const SAMPLE_WIDTH = spacing[8] * 6;

function pct(v: number | null | undefined): string {
  return v == null ? "—" : `${(v * 100).toFixed(1)}%`;
}

function num(v: number | null | undefined, digits = 0): string {
  return v == null ? "—" : v.toFixed(digits);
}

function two(n: number): string {
  return String(n).padStart(2, "0");
}

/** The title the server gives an untitled sample: its submission time. */
function submissionStamp(d: Date): string {
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())} ${two(d.getHours())}:${two(d.getMinutes())}:${two(d.getSeconds())}`;
}

function useReasonText(): (reason: UnavailableReason, detail: string) => string {
  const t = useT();
  return (reason, detail) => {
    if (reason === "") return "";
    const text = t(REASON_KEYS[reason]);
    return reason === "param_not_accepted" || reason === "capability_missing" ? `${text}: ${detail}` : text;
  };
}

/** A hypothesis with its wrong words marked against the reference. */
function DiffLine(props: { diff: DiffToken[] | undefined; text: string }): ReactElement {
  if (!props.diff || props.diff.length === 0) return <span>{props.text}</span>;
  const parts: ReactNode[] = [];
  props.diff.forEach((d, i) => {
    if (i > 0) parts.push(" ");
    if (d.op === "equal") {
      parts.push(<span key={i}>{d.hyp}</span>);
    } else if (d.op === "delete") {
      parts.push(
        <span key={i} style={{ color: cssVar("error"), textDecoration: "line-through" }} title={d.ref ?? ""}>
          {d.ref}
        </span>
      );
    } else {
      parts.push(
        <span key={i} style={{ color: cssVar("error") }} title={d.ref ?? ""}>
          {d.hyp}
        </span>
      );
    }
  });
  return <span>{parts}</span>;
}

function Availability(props: { config: BenchConfig }): ReactElement {
  const t = useT();
  const reasonText = useReasonText();
  const c = props.config;
  return (
    <Space size={spacing[1]} wrap>
      {c.available === true ? (
        <Tag color="success">{t(K.available)}</Tag>
      ) : c.available === false ? (
        <Tooltip title={reasonText(c.unavailable_reason, c.unavailable_detail)}>
          <Tag color="warning">{t(K.unavailable)}</Tag>
        </Tooltip>
      ) : (
        <Tooltip title={reasonText(c.unavailable_reason, c.unavailable_detail)}>
          <Tag>{t(K.unknown)}</Tag>
        </Tooltip>
      )}
      {c.license ? <Tag>{c.license}</Tag> : null}
    </Space>
  );
}

// ── add a sample ────────────────────────────────────────────────────────

interface SampleFormValues {
  title?: string;
  reference?: string;
  category: SampleCategory;
  language: string;
  entities?: string;
  transcribe: boolean;
}

function AddSampleCard(): ReactElement {
  const t = useT();
  const { message } = AntApp.useApp();
  const upload = useUploadSample();
  const [form] = Form.useForm<SampleFormValues>();
  const [recorded, setRecorded] = useState<File | null>(null);
  const [files, setFiles] = useState<UploadFile[]>([]);
  const [recorderKey, setRecorderKey] = useState(0);
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(id);
  }, []);
  const uploaded = files[0]?.originFileObj;
  const audio: File | undefined = recorded ?? uploaded;

  const submit = (v: SampleFormValues): void => {
    if (audio === undefined) {
      void message.warning(t(K.needsAudio));
      return;
    }
    const fd = new FormData();
    fd.append("title", v.title ?? "");
    fd.append("reference", v.reference ?? "");
    fd.append("category", v.category);
    fd.append("language", v.language);
    fd.append("entities", JSON.stringify((v.entities ?? "").split(",").map((s) => s.trim()).filter(Boolean)));
    fd.append("transcribe", v.transcribe ? "true" : "false");
    fd.append("audio_file", audio, audio.name);
    upload.mutate(fd, {
      onSuccess: (s) => {
        void message.success(`${t(K.added)}: ${s.title}`);
        form.resetFields();
        setFiles([]);
        setRecorded(null);
        setRecorderKey((k) => k + 1);
      },
      onError: () => void message.error(t(K.saveError)),
    });
  };

  return (
    <Card size="small" title={t(K.sampleAdd)} data-testid="bench-add-sample">
      <Form<SampleFormValues>
        form={form}
        layout="vertical"
        initialValues={{ category: "plain", language: "ru", transcribe: true }}
        onFinish={submit}
      >
        <Form.Item label={t(K.sampleAudio)} required>
          <Space wrap align="start" size={spacing[4]}>
            <Recorder key={recorderKey} onRecorded={setRecorded} disabled={uploaded !== undefined} />
            <Typography.Text type="secondary">{t(K.sampleOr)}</Typography.Text>
            <Upload
              accept="audio/*,video/webm"
              maxCount={1}
              beforeUpload={() => false}
              fileList={files}
              disabled={recorded !== null}
              onChange={({ fileList }) => setFiles(fileList)}
            >
              <Button disabled={recorded !== null}>{t(K.sampleUpload)}</Button>
            </Upload>
          </Space>
        </Form.Item>
        <Form.Item name="title" label={t(K.colTitle)}>
          <Input data-testid="bench-sample-title" placeholder={`${t(K.titlePlaceholder)} ${submissionStamp(now)}`} />
        </Form.Item>
        <Form.Item name="reference" label={t(K.refEdit)}>
          <Input.TextArea autoSize data-testid="bench-sample-reference" placeholder={t(K.refPlaceholder)} />
        </Form.Item>
        <Space wrap>
          <Form.Item name="category" label={t(K.colCategory)}>
            <Select style={{ minWidth: spacing[8] * 3 }} options={SAMPLE_CATEGORIES.map((c) => ({ value: c, label: c }))} />
          </Form.Item>
          <Form.Item name="language" label={t(K.colLanguage)}>
            <Select style={{ minWidth: spacing[8] * 2 }} options={SAMPLE_LANGUAGES.map((c) => ({ value: c, label: c }))} />
          </Form.Item>
        </Space>
        <Form.Item name="entities" label={t(K.sampleEntities)} extra={t(K.sampleEntitiesHint)}>
          <Input />
        </Form.Item>
        <Form.Item name="transcribe" valuePropName="checked">
          <Checkbox data-testid="bench-sample-transcribe">{t(K.transcribeNow)}</Checkbox>
        </Form.Item>
        <Button type="primary" htmlType="submit" loading={upload.isPending} data-testid="bench-sample-submit">
          {t(K.save)}
        </Button>
      </Form>
    </Card>
  );
}

// ── the matrix ──────────────────────────────────────────────────────────

function ReferenceEditor(props: { sample: BenchSample; open: boolean; onClose: () => void }): ReactElement {
  const t = useT();
  const update = useUpdateSample();
  const [text, setText] = useState(props.sample.reference);
  useEffect(() => {
    if (props.open) setText(props.sample.reference);
  }, [props.open, props.sample.reference]);
  return (
    <SkinDialog
      open={props.open}
      title={`${t(K.refEdit)}: ${props.sample.title}`}
      dismissLabel={t(K.cancel)}
      onClose={props.onClose}
      data-testid="bench-reference-dialog"
      footer={
        <Space>
          <Button
            data-analytics="none"
            data-analytics-reason="internal benchmark tool of the stand, not a product funnel"
            onClick={props.onClose}
          >
            {t(K.cancel)}
          </Button>
          <Button
            type="primary"
            loading={update.isPending}
            data-testid="bench-reference-save"
            data-analytics="none"
            data-analytics-reason="internal benchmark tool of the stand, not a product funnel"
            onClick={() => update.mutate({ id: props.sample.id, patch: { reference: text } }, { onSuccess: props.onClose })}
          >
            {t(K.save)}
          </Button>
        </Space>
      }
    >
      <Space direction="vertical" style={{ width: "100%" }}>
        <Input.TextArea
          autoSize={{ minRows: 3 }}
          value={text}
          onChange={(e) => setText(e.target.value)}
          data-testid="bench-reference-input"
        />
        <Typography.Text type="secondary">{t(K.refHint)}</Typography.Text>
      </Space>
    </SkinDialog>
  );
}

function SampleHeader(props: { sample: BenchSample }): ReactElement {
  const t = useT();
  const s = props.sample;
  const transcribe = useTranscribeSample();
  const remove = useDeleteSample();
  const [editing, setEditing] = useState(false);
  const [confirming, setConfirming] = useState(false);
  return (
    <Space direction="vertical" size={spacing[1]} style={{ width: "100%" }} data-testid="bench-row">
      <Space wrap size={spacing[1]}>
        <Typography.Text strong data-testid="bench-row-title">
          {s.title}
        </Typography.Text>
        <Tag>{s.category}</Tag>
        <Tag>{s.language}</Tag>
      </Space>
      <audio controls preload="none" src={sampleAudioUrl(s.id)} style={{ width: "100%" }} />
      {s.has_reference ? (
        <Typography.Paragraph style={{ marginBottom: 0 }} data-testid="bench-row-reference">
          {s.reference}
        </Typography.Paragraph>
      ) : (
        <Typography.Text type="secondary" data-testid="bench-row-reference">
          {t(K.refNone)}
        </Typography.Text>
      )}
      <Space wrap size={spacing[1]}>
        <Button size="small" data-analytics="none" data-analytics-reason="internal benchmark tool of the stand, not a product funnel" data-testid="bench-row-edit-reference" onClick={() => setEditing(true)}>
          {t(K.refEdit)}
        </Button>
        <Button
          size="small"
          data-analytics="none" data-analytics-reason="internal benchmark tool of the stand, not a product funnel"
          data-testid="bench-row-transcribe"
          loading={transcribe.isPending}
          onClick={() => transcribe.mutate(s.id)}
        >
          {t(K.transcribe)}
        </Button>
        <Button
          size="small"
          danger
          data-analytics="none"
          data-analytics-reason="internal benchmark tool of the stand, not a product funnel"
          onClick={() => setConfirming(true)}
        >
          {t(K.sampleDelete)}
        </Button>
      </Space>
      <ReferenceEditor sample={s} open={editing} onClose={() => setEditing(false)} />
      <SkinConfirm
        open={confirming}
        danger
        title={t(K.deleteQuestion)}
        body={s.title}
        confirmLabel={t(K.deleteYes)}
        cancelLabel={t(K.cancel)}
        confirming={remove.isPending}
        onCancel={() => setConfirming(false)}
        onConfirm={() => remove.mutate(s.id, { onSettled: () => setConfirming(false) })}
      />
    </Space>
  );
}

/** Engine decoder identifiers, shown as they are (not translatable words). */
function decodingLabel(d: CellDecoding): string {
  const parts = [d.method ?? ""];
  if (d.beam) parts.push(`beam=${d.beam}`);
  if (d.hotwords) parts.push(`hotwords=${d.hotwords}`);
  return parts.join(" ");
}

function CellView(props: { cell: MatrixCell | undefined }): ReactElement {
  const t = useT();
  const c = props.cell;
  if (c === undefined) return <Typography.Text type="secondary">{t(K.notRun)}</Typography.Text>;
  if (c.status === "pending") return <Typography.Text type="secondary">{t(K.pending)}</Typography.Text>;
  if (c.status === "failed") {
    return (
      <Tooltip title={c.error}>
        <Typography.Text type="danger">{t(K.failed)}</Typography.Text>
      </Tooltip>
    );
  }
  return (
    <Space direction="vertical" size={spacing[1]} data-testid="bench-cell">
      {c.scored ? <DiffLine diff={c.metrics.diff} text={c.hypothesis} /> : <span>{c.hypothesis}</span>}
      <Space size={spacing[1]} wrap>
        {c.scored ? (
          <Tag color={(c.metrics.wer ?? 0) === 0 ? "success" : "default"} data-testid="bench-cell-wer">
            {`${t(K.colWer)} ${pct(c.metrics.wer)}`}
          </Tag>
        ) : c.metrics_stale ? (
          <Tag color="processing">{t(K.stale)}</Tag>
        ) : (
          <Tag data-testid="bench-cell-no-reference">{t(K.noReference)}</Tag>
        )}
        <Typography.Text type="secondary">{`${num(c.infer_ms)} ${t(K.ms)}`}</Typography.Text>
        {c.decoding?.method ? (
          <Tooltip title={JSON.stringify(c.decoding)}>
            <Tag data-testid="bench-cell-decoding">{decodingLabel(c.decoding)}</Tag>
          </Tooltip>
        ) : null}
      </Space>
    </Space>
  );
}

function SummaryCell(props: { s: ColumnSummary | undefined }): ReactElement {
  const t = useT();
  const s = props.s;
  if (s === undefined) return <span />;
  return (
    <Space direction="vertical" size={0} data-testid="bench-summary-cell">
      <Typography.Text strong>{`${t(K.colWer)} ${pct(s.wer)} · ${t(K.colCer)} ${pct(s.cer)}`}</Typography.Text>
      <Typography.Text type="secondary">{`${t(K.colP50)} ${num(s.latency_p50_ms)} · ${s.samples} ${t(K.sumSamples)}`}</Typography.Text>
      {s.no_reference > 0 ? <Typography.Text type="secondary">{`${t(K.sumNoRef)}: ${s.no_reference}`}</Typography.Text> : null}
      {s.stale > 0 ? <Typography.Text type="secondary">{`${t(K.sumStale)}: ${s.stale}`}</Typography.Text> : null}
      {s.failed > 0 ? <Typography.Text type="danger">{`${t(K.sumFailed)}: ${s.failed}`}</Typography.Text> : null}
    </Space>
  );
}

function SkippedNotice(props: { skipped: SkippedConfig[] }): ReactElement | null {
  const t = useT();
  const reasonText = useReasonText();
  if (props.skipped.length === 0) return null;
  return (
    <Typography.Text type="warning" data-testid="bench-run-skipped">
      {t(K.runSkipped)}{" "}
      {props.skipped.map((s) => `${s.name} (${reasonText(s.reason, s.detail)})`).join("; ")}
    </Typography.Text>
  );
}

function MatrixTable(props: { matrix: BenchMatrix }): ReactElement {
  const t = useT();
  const m = props.matrix;
  const cellAt = useMemo(() => {
    const map = new Map<string, MatrixCell>();
    for (const c of m.cells) map.set(`${c.sample_id}/${c.config_id}`, c);
    return map;
  }, [m.cells]);
  const summaryOf = useMemo(() => new Map(m.summary.map((s) => [s.config_id, s])), [m.summary]);
  const columns: TableColumnsType<BenchSample> = [
    {
      key: "sample",
      title: t(K.colSample),
      fixed: "left",
      width: SAMPLE_WIDTH,
      render: (_, s) => <SampleHeader sample={s} />,
    },
    ...m.columns.map((c) => ({
      key: c.id,
      width: CELL_WIDTH,
      title: (
        <Space direction="vertical" size={0}>
          <Typography.Text strong>{c.name}</Typography.Text>
          <Typography.Text type="secondary" style={{ fontWeight: "normal" }}>
            {c.model}
          </Typography.Text>
          {m.run === null ? <Availability config={c} /> : null}
        </Space>
      ),
      render: (_: unknown, s: BenchSample) => <CellView cell={cellAt.get(`${s.id}/${c.id}`)} />,
    })),
  ];
  return (
    <Table<BenchSample>
      data-testid="bench-matrix"
      size="small"
      bordered
      rowKey="id"
      pagination={false}
      tableLayout="fixed"
      scroll={{ x: "max-content" }}
      dataSource={m.samples}
      columns={columns}
      locale={{ emptyText: <Empty description={t(K.noSamples)} /> }}
      summary={() => (
        <Table.Summary fixed="bottom">
          <Table.Summary.Row>
            <Table.Summary.Cell index={0}>
              <Typography.Text strong>{t(K.sumRow)}</Typography.Text>
            </Table.Summary.Cell>
            {m.columns.map((c, i) => (
              <Table.Summary.Cell key={c.id} index={i + 1}>
                <SummaryCell s={summaryOf.get(c.id)} />
              </Table.Summary.Cell>
            ))}
          </Table.Summary.Row>
        </Table.Summary>
      )}
    />
  );
}

function MatrixTab(props: { configs: BenchConfig[] }): ReactElement {
  const t = useT();
  const runs = useRuns();
  const [runId, setRunId] = useState<string | null>(null);
  const matrix = useMatrix(runId);
  const createRun = useCreateRun();
  const runList = loadedRowsOrEmpty(loadStateFromQuery(runs));
  const latestRun = runList[0];
  const active = props.configs.filter((c) => c.active);
  const shownRun = runId === null ? latestRun : runList.find((r) => r.id === runId);
  const skipped = shownRun?.skipped ?? [];
  return (
    <Space direction="vertical" style={{ width: "100%" }} size={spacing[4]}>
      <AddSampleCard />
      <Space wrap>
        <Select<string>
          style={{ minWidth: spacing[8] * 6 }}
          placeholder={t(K.runPick)}
          value={runId ?? "latest"}
          onChange={(v) => setRunId(v === "latest" ? null : v)}
          options={[
            { value: "latest", label: t(K.latest) },
            ...runList.map((r) => ({
              value: r.id,
              label: `${new Date(r.created_at).toLocaleString()} · ${r.title || r.configs.length} · ${r.cells_done}/${r.cells} · ${r.status}`,
            })),
          ]}
        />
        <Button
          type="primary"
          data-analytics="none" data-analytics-reason="internal benchmark tool of the stand, not a product funnel"
          loading={createRun.isPending}
          disabled={active.length === 0 || (matrix.data?.samples.length ?? 0) === 0}
          onClick={() => createRun.mutate({}, { onSuccess: () => setRunId(null) })}
        >
          {t(K.runAll)}
        </Button>
        {active.length === 0 ? <Typography.Text type="secondary">{t(K.needsConfigs)}</Typography.Text> : null}
        <Button href={matrixExportUrl(runId, "json")}>{t(K.exportJson)}</Button>
        <Button href={matrixExportUrl(runId, "csv")}>{t(K.exportCsv)}</Button>
      </Space>
      <SkippedNotice skipped={skipped} />
      <LoadBoundary state={loadStateFromQuery(matrix)} onRetry={() => void matrix.refetch()}>
        {(m) => (
          <>
            <MatrixTable matrix={m} />
            <Typography.Text type="secondary">
              {t(K.normalization)} {m.normalization ?? "—"}
            </Typography.Text>
          </>
        )}
      </LoadBoundary>
    </Space>
  );
}

// ── configurations ──────────────────────────────────────────────────────

interface ConfigFormValues {
  name: string;
  model: string;
  language?: string;
  beam_size?: number;
  decoding?: string;
  prompt?: string;
  hotwords?: string;
}

function ConfigsTab(props: { configs: BenchConfig[] }): ReactElement {
  const t = useT();
  const models = useEngineModels();
  const save = useSaveConfig();
  const remove = useDeleteConfig();
  const reasonText = useReasonText();
  const [form] = Form.useForm<ConfigFormValues>();
  return (
    <Space direction="vertical" style={{ width: "100%" }} size={spacing[4]}>
      <Table<BenchConfig>
        size="small"
        rowKey="id"
        pagination={false}
        scroll={{ x: "max-content" }}
        dataSource={props.configs}
        data-testid="bench-configs"
        columns={[
          {
            title: t(K.colActive),
            render: (_, c) => <Switch checked={c.active} onChange={(active) => save.mutate({ ...c, active })} />,
          },
          { title: t(K.colConfig), dataIndex: "name" },
          { title: t(K.colModel), dataIndex: "model" },
          {
            title: t(K.colEngine),
            render: (_, c) => (
              <Space direction="vertical" size={0}>
                <Availability config={c} />
                {c.available === false ? (
                  <Typography.Text type="secondary">{reasonText(c.unavailable_reason, c.unavailable_detail)}</Typography.Text>
                ) : null}
              </Space>
            ),
          },
          { title: t(K.colLicense), render: (_, c) => c.license ?? "—" },
          {
            title: t(K.colParams),
            render: (_, c) => (
              <Space wrap>
                {Object.entries(c.params).map(([k, v]) => (
                  <Tag key={k}>{`${k}=${String(v)}`}</Tag>
                ))}
              </Space>
            ),
          },
          {
            title: "",
            render: (_, c) => (
              <Button danger size="small" data-analytics="none" data-analytics-reason="internal benchmark tool of the stand, not a product funnel" onClick={() => remove.mutate(c.id)}>
                {t(K.configDelete)}
              </Button>
            ),
          },
        ]}
      />
      <Card size="small" title={t(K.configAdd)}>
        <Form<ConfigFormValues>
          form={form}
          layout="vertical"
          onFinish={(v) => {
            const params = Object.fromEntries(
              Object.entries({
                language: v.language, beam_size: v.beam_size, decoding: v.decoding, prompt: v.prompt, hotwords: v.hotwords,
              }).filter(([, x]) => x !== undefined && x !== null && x !== "")
            );
            save.mutate(
              { name: v.name, model: v.model, params, active: true, position: props.configs.length },
              { onSuccess: () => form.resetFields() }
            );
          }}
        >
          <Space wrap align="start">
            <Form.Item name="name" label={t(K.configName)} rules={[{ required: true }]}>
              <Input />
            </Form.Item>
            <Form.Item name="model" label={t(K.colModel)} rules={[{ required: true }]}>
              <Select
                style={{ minWidth: spacing[8] * 4 }}
                loading={models.isLoading}
                options={loadedRowsOrEmpty(loadStateFromQuery(models)).map((m) => ({
                  value: m.id,
                  label: m.license ? `${m.id} · ${m.license}` : m.id,
                }))}
              />
            </Form.Item>
            <Form.Item name="language" label={t(K.configLanguage)}>
              <Select allowClear style={{ minWidth: spacing[8] * 2 }} options={["ru", "en"].map((c) => ({ value: c, label: c }))} />
            </Form.Item>
            <Form.Item name="beam_size" label={t(K.configBeam)}>
              <InputNumber min={1} max={20} />
            </Form.Item>
            <Form.Item name="decoding" label={t(K.configDecoding)}>
              <Select
                allowClear
                style={{ minWidth: spacing[8] * 4 }}
                options={["greedy_search", "modified_beam_search"].map((c) => ({ value: c, label: c }))}
              />
            </Form.Item>
          </Space>
          <Form.Item name="prompt" label={t(K.configPrompt)}>
            <Input />
          </Form.Item>
          <Form.Item name="hotwords" label={t(K.configHotwords)}>
            <Input />
          </Form.Item>
          <Button type="primary" htmlType="submit" loading={save.isPending}>
            {t(K.save)}
          </Button>
        </Form>
      </Card>
    </Space>
  );
}

// ── page ────────────────────────────────────────────────────────────────

export function BenchmarkPage(): ReactElement {
  const configs = useConfigs();
  // SkinTheme carries the --stapel-* variables the diff colours read.
  return (
    <SkinTheme surface="bare" data-testid="benchmark">
      <AntApp>
        <LoadBoundary state={loadStateFromQuery(configs)} onRetry={() => void configs.refetch()}>
          {(configList) => <BenchmarkBody configList={configList} />}
        </LoadBoundary>
      </AntApp>
    </SkinTheme>
  );
}

function BenchmarkBody(props: { configList: BenchConfig[] }): ReactElement {
  const t = useT();
  const latest = useMatrix(null);
  const { configList } = props;
  return (
    <Space direction="vertical" style={{ width: "100%" }} size={spacing[4]}>
      <Card>
        <Typography.Title level={3} style={{ marginTop: 0 }}>
          {t(K.title)}
        </Typography.Title>
        <Space size={spacing[8]} wrap>
          <Statistic title={t(K.samples)} value={latest.data?.samples.length ?? 0} />
          <Statistic title={t(K.configs)} value={configList.filter((c) => c.active).length} />
        </Space>
      </Card>
      <Tabs
        items={[
          { key: "matrix", label: t(K.tabMatrix), children: <MatrixTab configs={configList} /> },
          { key: "configs", label: t(K.tabConfigs), children: <ConfigsTab configs={configList} /> },
        ]}
      />
    </Space>
  );
}
