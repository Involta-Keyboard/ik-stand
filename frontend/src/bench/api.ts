/**
 * Speech benchmark API (`/ik-stand/api/bench/…`, apps/ik_stand on the stand
 * backend) and its react-query hooks. Metrics are computed by ik-engine
 * (`POST /v1/score`); this side only shows them.
 */
import { createStapelClient } from "@stapel/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

export const BENCH_API_BASE = "/ik-stand/api/";

const client = createStapelClient({ baseUrl: BENCH_API_BASE });

export type SampleCategory = "plain" | "long" | "fast" | "mixed" | "names" | "noisy" | "numbers";
export const SAMPLE_CATEGORIES: readonly SampleCategory[] = [
  "plain", "long", "fast", "mixed", "names", "noisy", "numbers",
];
export const SAMPLE_LANGUAGES: readonly string[] = ["ru", "en", "mixed"];

export interface BenchSample {
  id: string;
  title: string;
  reference: string;
  has_reference: boolean;
  reference_version: number;
  reference_updated_at: string | null;
  category: SampleCategory;
  language: string;
  entities: string[];
  audio_filename: string;
  audio_content_type: string;
  audio_sha256: string;
  audio_bytes: number;
  audio_duration: number | null;
  source_filename: string;
  source_content_type: string;
  source_bytes: number | null;
  created_at: string;
}

export interface BenchParams {
  language?: string;
  beam_size?: number;
  decoding?: string;
  prompt?: string;
  hotwords?: string;
}

export type UnavailableReason =
  | ""
  | "engine_unreachable"
  | "model_not_served"
  | "model_error"
  | "param_not_accepted"
  | "capability_missing";

export interface BenchConfig {
  id: string;
  name: string;
  model: string;
  params: BenchParams;
  active: boolean;
  position: number;
  available: boolean | null;
  unavailable_reason: UnavailableReason;
  unavailable_detail: string;
  license: string | null;
  loaded: boolean;
}

export interface DiffToken {
  op: "equal" | "replace" | "insert" | "delete";
  hyp: string | null;
  ref: string | null;
}

export interface CellMetrics {
  normalization?: string;
  wer?: number;
  cer?: number;
  wer_cased?: number;
  case_acc?: number | null;
  punct_f1?: number | null;
  entity_acc?: number | null;
  ref_words?: number;
  diff?: DiffToken[];
}

export interface MatrixCell {
  sample_id: string;
  config_id: string;
  run_id: string;
  status: "pending" | "done" | "failed";
  attempts: number;
  hypothesis: string;
  scored: boolean;
  metrics_stale: boolean;
  metrics: CellMetrics;
  infer_ms: number | null;
  rtf: number | null;
  duration: number | null;
  error: string;
  /** Decoder the engine reports it ran for this cell. */
  decoding: CellDecoding | null;
}

export interface CellDecoding {
  method?: string;
  beam?: number | null;
  hotwords?: number;
  audio_ctx?: number;
}

export interface ColumnSummary {
  config_id: string;
  name: string;
  model: string;
  samples: number;
  failed: number;
  pending: number;
  no_reference: number;
  stale: number;
  wer: number | null;
  cer: number | null;
  wer_cased: number | null;
  case_acc: number | null;
  punct_f1: number | null;
  entity_acc: number | null;
  rtf: number | null;
  latency_p50_ms: number | null;
  latency_p95_ms: number | null;
}

export interface SkippedConfig {
  id: string;
  name: string;
  model: string;
  reason: UnavailableReason;
  detail: string;
}

export interface BenchRun {
  id: string;
  title: string;
  configs: { id: string; name: string; model: string; params: BenchParams }[];
  skipped: SkippedConfig[];
  status: "queued" | "running" | "done" | "failed";
  created_at: string;
  finished_at: string | null;
  cells: number;
  cells_done: number;
}

export interface BenchMatrix {
  run: BenchRun | null;
  samples: BenchSample[];
  columns: BenchConfig[];
  cells: MatrixCell[];
  summary: ColumnSummary[];
  normalization: string | null;
}

export interface EngineModel {
  id: string;
  languages: string[];
  loaded: boolean;
  error: string | null;
  license: string | null;
}

export const benchQueryKeys = {
  all: ["bench"] as const,
  configs: () => ["bench", "configs"] as const,
  runs: () => ["bench", "runs"] as const,
  matrix: (runId: string | null) => ["bench", "matrix", runId ?? "latest"] as const,
  models: () => ["bench", "models"] as const,
};

export function sampleAudioUrl(sampleId: string): string {
  return `${BENCH_API_BASE}bench/samples/${sampleId}/audio`;
}

export function matrixExportUrl(runId: string | null, file: "csv" | "json"): string {
  const run = runId === null ? "" : `run=${runId}&`;
  return `${BENCH_API_BASE}bench/matrix/export?${run}file=${file}`;
}

export function useConfigs() {
  return useQuery({ queryKey: benchQueryKeys.configs(), queryFn: () => client.get<BenchConfig[]>("bench/configs") });
}

export function useEngineModels() {
  return useQuery({ queryKey: benchQueryKeys.models(), queryFn: () => client.get<EngineModel[]>("bench/models") });
}

export function useRuns() {
  return useQuery({
    queryKey: benchQueryKeys.runs(),
    queryFn: () => client.get<BenchRun[]>("bench/runs"),
    refetchInterval: (q) => {
      const runs = q.state.data;
      return runs !== undefined && runs.some((r) => r.status === "queued" || r.status === "running") ? 3000 : false;
    },
  });
}

/** The matrix; `runId` null = the latest cell of every pair across runs. */
export function useMatrix(runId: string | null) {
  return useQuery({
    queryKey: benchQueryKeys.matrix(runId),
    queryFn: () => client.get<BenchMatrix>(runId === null ? "bench/matrix" : `bench/matrix?run=${runId}`),
    refetchInterval: (q) => {
      const cells = q.state.data?.cells;
      return cells !== undefined && cells.some((c) => c.status === "pending" || c.metrics_stale) ? 3000 : false;
    },
  });
}

function useInvalidate() {
  const qc = useQueryClient();
  return () => qc.invalidateQueries({ queryKey: benchQueryKeys.all });
}

export function useCreateRun() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (body: { config_ids?: string[]; sample_ids?: string[]; title?: string }) =>
      client.post<BenchRun>("bench/runs", body),
    onSuccess: invalidate,
  });
}

export function useTranscribeSample() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (sampleId: string) => client.post<BenchRun>(`bench/samples/${sampleId}/transcribe`, {}),
    onSuccess: invalidate,
  });
}

export function useDeleteRun() {
  const invalidate = useInvalidate();
  return useMutation({ mutationFn: (id: string) => client.delete(`bench/runs/${id}`), onSuccess: invalidate });
}

export function useUploadSample() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (form: FormData) => client.post<BenchSample>("bench/samples", form),
    onSuccess: invalidate,
  });
}

export function useUpdateSample() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (v: { id: string; patch: Partial<Pick<BenchSample, "title" | "reference" | "category" | "language" | "entities">> }) =>
      client.patch<BenchSample>(`bench/samples/${v.id}`, v.patch),
    onSuccess: invalidate,
  });
}

export function useDeleteSample() {
  const invalidate = useInvalidate();
  return useMutation({ mutationFn: (id: string) => client.delete(`bench/samples/${id}`), onSuccess: invalidate });
}

export function useSaveConfig() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (c: Partial<BenchConfig> & { name: string; model: string }) => {
      const body = { name: c.name, model: c.model, params: c.params, active: c.active, position: c.position };
      return c.id ? client.patch<BenchConfig>(`bench/configs/${c.id}`, body) : client.post<BenchConfig>("bench/configs", body);
    },
    onSuccess: invalidate,
  });
}

export function useDeleteConfig() {
  const invalidate = useInvalidate();
  return useMutation({ mutationFn: (id: string) => client.delete(`bench/configs/${id}`), onSuccess: invalidate });
}
