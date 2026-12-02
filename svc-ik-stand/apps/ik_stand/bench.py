"""Benchmark matrix: create a run, fill its cells through the engine, report.

The engine does the work twice over: ``POST /v1/audio/transcriptions`` runs a
model, ``POST /v1/score`` scores the hypothesis under the engine's one
normalisation version — the stand never computes a metric of its own, so the
web matrix and ``ik-bench`` cannot disagree.

Availability is the engine's answer, not a list kept here: a configuration
runs only when ``GET /v1/models`` lists its model (with no load error), the
transcription form accepts every parameter it sets (``/openapi.json``), and a
loaded model's capabilities cover them (beam, hotwords, prompt). A new run
leaves out what fails that and records why (``BenchRun.skipped``) instead of
failing every cell of that column three times. When the engine cannot be
asked at all, nothing is skipped: the cells retry and say what happened.

References: a cell is scored against its sample's reference when it is
filled, and again whenever that reference is edited (``rescore_sample``;
cells the request could not re-score are picked up by the worker). Only a
cell scored against the sample's current reference counts in a summary;
cells without a reference and cells awaiting a re-score are counted apart.
"""

from __future__ import annotations

import csv
import io
import logging
import statistics
import threading
import time
from dataclasses import dataclass, field

import requests
from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import BenchConfig, BenchResult, BenchRun, BenchSample, ResultStatus, RunStatus

logger = logging.getLogger(__name__)

#: A cell that failed this many times stays failed; the run still finishes.
MAX_ATTEMPTS = 3

#: Configuration params = the engine's transcription form fields.
PARAM_KEYS = ("language", "beam_size", "decoding", "prompt", "hotwords")

#: Seconds an engine status answer is reused (config list, run creation).
STATUS_TTL_S = 10.0

# Reasons a configuration is not runnable (the UI translates the code).
REASON_ENGINE_UNREACHABLE = "engine_unreachable"
REASON_NOT_SERVED = "model_not_served"
REASON_MODEL_ERROR = "model_error"
REASON_PARAM_NOT_ACCEPTED = "param_not_accepted"
REASON_CAPABILITY_MISSING = "capability_missing"


def _conf() -> dict:
    return settings.IK_BENCH


def engine_url() -> str:
    """The engine's base (``…/v1``), the same one stapel-agent's STT uses."""
    return _conf()["ENGINE_URL"].rstrip("/")


def _headers() -> dict:
    key = _conf().get("API_KEY")
    return {"Authorization": f"Bearer {key}"} if key else {}


def engine_models() -> list[dict]:
    resp = requests.get(f"{engine_url()}/models", headers=_headers(), timeout=10)
    resp.raise_for_status()
    body = resp.json()
    return body.get("data", body) if isinstance(body, dict) else body


def _transcription_form_fields() -> set[str] | None:
    """Form fields ``POST /v1/audio/transcriptions`` declares, from the
    engine's OpenAPI document; None when it cannot be read."""
    root = engine_url()
    root = root[: -len("/v1")] if root.endswith("/v1") else root
    try:
        doc = requests.get(f"{root}/openapi.json", headers=_headers(), timeout=5).json()
        body = doc["paths"]["/v1/audio/transcriptions"]["post"]["requestBody"]["content"]
        schema = next(iter(body.values()))["schema"]
        if "$ref" in schema:
            schema = doc["components"]["schemas"][schema["$ref"].rsplit("/", 1)[-1]]
        return set(schema.get("properties", {}))
    except Exception as exc:  # an engine without the document is not an error
        logger.info("engine openapi not readable: %s", exc)
        return None


@dataclass
class EngineStatus:
    reachable: bool
    models: dict[str, dict] = field(default_factory=dict)
    form_fields: set[str] | None = None
    error: str = ""


_status_lock = threading.Lock()
_status_cache: tuple[float, EngineStatus] | None = None


def engine_status(*, fresh: bool = False) -> EngineStatus:
    global _status_cache
    with _status_lock:
        if not fresh and _status_cache and time.monotonic() - _status_cache[0] < STATUS_TTL_S:
            return _status_cache[1]
    try:
        models = {m["id"]: m for m in engine_models() if isinstance(m, dict) and m.get("id")}
        status = EngineStatus(reachable=True, models=models, form_fields=_transcription_form_fields())
    except Exception as exc:
        status = EngineStatus(reachable=False, error=f"{type(exc).__name__}: {exc}"[:300])
    with _status_lock:
        _status_cache = (time.monotonic(), status)
    return status


def _set(value) -> bool:
    return value not in (None, "")


def _needed_capabilities(params: dict) -> list[str]:
    caps = []
    if _set(params.get("beam_size")) or (
        _set(params.get("decoding")) and params["decoding"] not in ("greedy", "greedy_search")
    ):
        caps.append("beam")
    if _set(params.get("hotwords")):
        caps.append("hotwords")
    if _set(params.get("prompt")):
        caps.append("prompt")
    return caps


@dataclass
class Availability:
    """Whether the engine can run a configuration right now.

    ``available`` is None when the engine could not be asked."""

    available: bool | None
    reason: str = ""
    detail: str = ""
    license: str | None = None
    loaded: bool = False


def availability(model: str, params: dict, status: EngineStatus) -> Availability:
    if not status.reachable:
        return Availability(None, REASON_ENGINE_UNREACHABLE, status.error)
    info = status.models.get(model)
    if info is None:
        return Availability(False, REASON_NOT_SERVED, model)
    lic = info.get("license")
    lic = str(lic) if lic not in (None, "") else None
    loaded = bool(info.get("loaded"))
    if info.get("error"):
        return Availability(False, REASON_MODEL_ERROR, str(info["error"])[:300], lic, loaded)
    sent = [k for k in PARAM_KEYS if _set((params or {}).get(k))]
    if status.form_fields is not None:
        missing = [k for k in sent if k not in status.form_fields]
        if missing:
            return Availability(False, REASON_PARAM_NOT_ACCEPTED, ", ".join(missing), lic, loaded)
    caps = info.get("capabilities")
    if isinstance(caps, dict):
        lacking = [c for c in _needed_capabilities(params or {}) if not caps.get(c)]
        if lacking:
            return Availability(False, REASON_CAPABILITY_MISSING, ", ".join(lacking), lic, loaded)
    return Availability(True, license=lic, loaded=loaded)


def config_snapshot(config: BenchConfig) -> dict:
    return {
        "id": str(config.id),
        "name": config.name,
        "model": config.model,
        "params": dict(config.params or {}),
    }


class RunRefused(ValueError):
    """A run cannot be created; ``code`` names the reason."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@transaction.atomic
def create_run(
    *,
    configs: list[BenchConfig],
    samples: list[BenchSample],
    user=None,
    title: str = "",
    status: EngineStatus | None = None,
) -> BenchRun:
    """Freeze samples × runnable configurations as a run of pending cells."""
    if not configs or not samples:
        raise RunRefused("empty")
    status = status if status is not None else engine_status()
    runnable, skipped = [], []
    for c in configs:
        a = availability(c.model, c.params or {}, status)
        if a.available is False:
            skipped.append({**config_snapshot(c), "reason": a.reason, "detail": a.detail})
        else:
            runnable.append(c)
    if not runnable:
        raise RunRefused("nothing_available")
    run = BenchRun.objects.create(
        title=title,
        configs=[config_snapshot(c) for c in runnable],
        skipped=skipped,
        created_by=user,
    )
    BenchResult.objects.bulk_create(
        [
            BenchResult(
                run=run,
                sample=s,
                config_id=c.id,
                reference=s.reference,
                reference_version=s.reference_version,
                audio_sha256=s.audio_sha256,
            )
            for s in samples
            for c in runnable
        ]
    )
    return run


def _claim() -> BenchResult | None:
    """Take the oldest pending cell; SKIP LOCKED lets several workers share."""
    with transaction.atomic():
        cell = (
            BenchResult.objects.select_for_update(skip_locked=True)
            .filter(status=ResultStatus.PENDING, attempts__lt=MAX_ATTEMPTS)
            .order_by("run__created_at", "id")
            .first()
        )
        if cell is None:
            return None
        cell.attempts += 1
        cell.save(update_fields=["attempts"])
        BenchRun.objects.filter(pk=cell.run_id, status=RunStatus.QUEUED).update(status=RunStatus.RUNNING)
        return cell


def _transcribe(sample: BenchSample, config: dict) -> dict:
    params = config.get("params") or {}
    lang = params.get("language", sample.language)
    data = {"model": config["model"], "response_format": "verbose_json"}
    if lang and lang not in ("mixed", "auto"):
        data["language"] = lang
    for key in ("prompt", "beam_size", "hotwords", "decoding"):
        if _set(params.get(key)):
            data[key] = params[key]
    resp = requests.post(
        f"{engine_url()}/audio/transcriptions",
        headers=_headers(),
        data=data,
        files={"file": (sample.audio_filename, bytes(sample.audio), sample.audio_content_type)},
        timeout=_conf()["TIMEOUT"],
    )
    resp.raise_for_status()
    return resp.json()


def _score(reference: str, hypothesis: str, entities: list[str]) -> dict:
    resp = requests.post(
        f"{engine_url()}/score",
        headers=_headers(),
        json={"reference": reference, "hypothesis": hypothesis, "entities": entities},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def _apply_score(cell: BenchResult, sample: BenchSample) -> None:
    """Score *cell* against *sample*'s current reference (none = no metrics).
    Reference, version and metrics change together."""
    reference = sample.reference if sample.has_reference else ""
    metrics = _score(reference, cell.hypothesis, list(sample.entities or [])) if reference else {}
    cell.reference = reference
    cell.reference_version = sample.reference_version
    cell.metrics = metrics
    cell.scored_at = timezone.now()


def process_one() -> bool:
    """Fill one cell, else re-score one stale cell. False when idle."""
    cell = _claim()
    if cell is None:
        return _rescore_one_stale()
    config = next((c for c in cell.run.configs if c["id"] == str(cell.config_id)), None)
    sample = cell.sample
    try:
        if config is None:
            raise RuntimeError("configuration missing from the run snapshot")
        out = _transcribe(sample, config)
        x = out.get("x_ik") or {}
        if x.get("audio_sha256") and x["audio_sha256"] != cell.audio_sha256:
            raise RuntimeError("engine hashed different audio than the sample holds")
        cell.hypothesis = out.get("text") or ""
        cell.infer_ms = x.get("infer_ms")
        cell.rtf = x.get("rtf")
        cell.duration = out.get("duration")
        # The decoder that actually ran (method, beam, hotwords count) is part of
        # the cell's provenance: a "beam" column is proven only by this field.
        cell.runtime = {**(x.get("runtime") or {}), "decoding": x.get("decoding")}
        _apply_score(cell, sample)
        cell.status = ResultStatus.DONE
        cell.error = ""
    except Exception as exc:  # recorded on the cell; the matrix carries on
        logger.warning("bench cell %s failed (attempt %s): %s", cell.pk, cell.attempts, exc)
        cell.error = f"{type(exc).__name__}: {exc}"[:2000]
        if cell.attempts >= MAX_ATTEMPTS:
            cell.status = ResultStatus.FAILED
    cell.finished_at = timezone.now()
    cell.save()
    _close_run_if_done(cell.run_id)
    return True


def _stale_cells():
    return BenchResult.objects.filter(status=ResultStatus.DONE).exclude(
        reference_version=F("sample__reference_version")
    )


def _rescore_one_stale() -> bool:
    with transaction.atomic():
        cell = _stale_cells().select_for_update(skip_locked=True, of=("self",)).order_by("id").first()
        if cell is None:
            return False
        sample = BenchSample.objects.defer("audio").get(pk=cell.sample_id)
        try:
            _apply_score(cell, sample)
        except Exception as exc:
            logger.warning("bench re-score of cell %s failed: %s", cell.pk, exc)
            return False  # the worker idles, then tries again
        cell.save(update_fields=["reference", "reference_version", "metrics", "scored_at"])
    return True


def rescore_sample(sample: BenchSample) -> tuple[int, int]:
    """Re-score every finished cell of *sample* against its current reference,
    hypotheses kept. Returns (re-scored, left for the worker)."""
    done = failed = 0
    for cell in BenchResult.objects.filter(sample=sample, status=ResultStatus.DONE).exclude(
        reference_version=sample.reference_version
    ):
        try:
            _apply_score(cell, sample)
        except Exception as exc:
            logger.warning("bench re-score of cell %s failed, the worker retries: %s", cell.pk, exc)
            failed += 1
            continue
        cell.save(update_fields=["reference", "reference_version", "metrics", "scored_at"])
        done += 1
    return done, failed


def _close_run_if_done(run_id) -> None:
    open_cells = BenchResult.objects.filter(
        run_id=run_id, status=ResultStatus.PENDING, attempts__lt=MAX_ATTEMPTS
    ).exists()
    if open_cells:
        return
    # A pending cell out of attempts is a failure that the last save left pending.
    BenchResult.objects.filter(run_id=run_id, status=ResultStatus.PENDING).update(status=ResultStatus.FAILED)
    failed = BenchResult.objects.filter(run_id=run_id, status=ResultStatus.FAILED).exists()
    BenchRun.objects.filter(pk=run_id).update(
        status=RunStatus.FAILED
        if failed and not BenchResult.objects.filter(run_id=run_id, status=ResultStatus.DONE).exists()
        else RunStatus.DONE,
        finished_at=timezone.now(),
    )


# ── matrix ──────────────────────────────────────────────────────────────


def cell_is_scored(cell: BenchResult, sample: BenchSample) -> bool:
    """Metrics of this cell belong to the reference the sample shows now."""
    return (
        cell.status == ResultStatus.DONE
        and sample.has_reference
        and bool(cell.reference.strip())
        and cell.reference_version == sample.reference_version
        and "wer" in (cell.metrics or {})
    )


@dataclass
class Matrix:
    """Rows, columns and the cell shown at each crossing.

    ``run`` None = the latest cell of every (sample, configuration) pair
    across runs; otherwise exactly that run's cells."""

    run: BenchRun | None
    samples: list[BenchSample]
    columns: list[dict]
    cells: dict[tuple[str, str], BenchResult]
    run_of_cell: dict[int, BenchRun]


def build_matrix(run: BenchRun | None = None) -> Matrix:
    if run is not None:
        results = list(run.results.select_related("sample").defer("sample__audio"))
        sample_ids = {r.sample_id for r in results}
        samples = list(BenchSample.objects.defer("audio").filter(pk__in=sample_ids))
        columns = [dict(c) for c in run.configs]
        cells = {(str(r.sample_id), str(r.config_id)): r for r in results}
        return Matrix(run, samples, columns, cells, {r.pk: run for r in results})

    samples = list(BenchSample.objects.defer("audio"))
    configs = list(BenchConfig.objects.all())
    cells: dict[tuple[str, str], BenchResult] = {}
    runs: dict[int, BenchRun] = {}
    run_by_id: dict = {}
    # Newest run first: the first cell met for a pair is the one shown, except
    # that a failed cell gives way to an older finished one.
    for r in BenchResult.objects.select_related("run").order_by("-run__created_at", "-id"):
        key = (str(r.sample_id), str(r.config_id))
        current = cells.get(key)
        if current is None or (current.status == ResultStatus.FAILED and r.status == ResultStatus.DONE):
            cells[key] = r
            run_by_id.setdefault(r.run_id, r.run)
            runs[r.pk] = run_by_id[r.run_id]
    used = {cfg for (_s, cfg) in cells}
    columns = [config_snapshot(c) for c in configs if c.active or str(c.id) in used]
    return Matrix(None, samples, columns, cells, runs)


def _pct(xs: list[float], p: float):
    if not xs:
        return None
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(round(p * (len(xs) - 1))))], 1)


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.mean(xs), 4) if xs else None


@dataclass
class ColumnSummary:
    config_id: str
    name: str
    model: str
    samples: int
    failed: int
    pending: int
    no_reference: int
    stale: int
    wer: float | None
    cer: float | None
    wer_cased: float | None
    case_acc: float | None
    punct_f1: float | None
    entity_acc: float | None
    rtf: float | None
    latency_p50_ms: float | None
    latency_p95_ms: float | None


def summarize(matrix: Matrix) -> list[ColumnSummary]:
    """Per-column aggregates over cells scored against the reference shown.
    WER is word-weighted (corpus WER), the rest are means over samples — the
    same definitions as ``ik-bench``. Latency and RTF cover every finished
    cell, reference or not: they do not depend on one."""
    by_sample = {str(s.id): s for s in matrix.samples}
    out = []
    for col in matrix.columns:
        mine = [
            (by_sample[s], c) for (s, cfg), c in matrix.cells.items() if cfg == col["id"] and s in by_sample
        ]
        done = [c for _s, c in mine if c.status == ResultStatus.DONE]
        scored = [c for s, c in mine if cell_is_scored(c, s)]
        no_ref = sum(1 for s, c in mine if c.status == ResultStatus.DONE and not s.has_reference)
        words = sum(c.metrics.get("ref_words", 0) for c in scored)
        audio_s = sum(c.duration or 0 for c in done)
        lat = [c.infer_ms for c in done if c.infer_ms is not None]
        out.append(
            ColumnSummary(
                config_id=col["id"],
                name=col["name"],
                model=col["model"],
                samples=len(scored),
                failed=sum(c.status == ResultStatus.FAILED for _s, c in mine),
                pending=sum(c.status == ResultStatus.PENDING for _s, c in mine),
                no_reference=no_ref,
                stale=len(done) - len(scored) - no_ref,
                wer=round(sum(c.metrics["wer"] * c.metrics.get("ref_words", 0) for c in scored) / words, 4)
                if words
                else None,
                cer=_mean([c.metrics.get("cer") for c in scored]),
                wer_cased=_mean([c.metrics.get("wer_cased") for c in scored]),
                case_acc=_mean([c.metrics.get("case_acc") for c in scored]),
                punct_f1=_mean([c.metrics.get("punct_f1") for c in scored]),
                entity_acc=_mean([c.metrics.get("entity_acc") for c in scored]),
                rtf=round(sum(c.infer_ms or 0 for c in done) / 1000 / audio_s, 4) if audio_s else None,
                latency_p50_ms=_pct(lat, 0.5),
                latency_p95_ms=_pct(lat, 0.95),
            )
        )
    return out


# ── export ──────────────────────────────────────────────────────────────

EXPORT_FIELDS = [
    "run",
    "sample",
    "sample_title",
    "category",
    "language",
    "has_reference",
    "reference_version",
    "config",
    "config_id",
    "model",
    "params",
    "status",
    "reference",
    "metrics_stale",
    "hypothesis",
    "wer",
    "cer",
    "wer_cased",
    "case_acc",
    "punct_f1",
    "entity_acc",
    "infer_ms",
    "duration",
    "rtf",
    "audio_sha256",
    "runtime",
    "normalization",
    "scored_at",
    "error",
]

_METRIC_KEYS = ("wer", "cer", "wer_cased", "case_acc", "punct_f1", "entity_acc")


def export_rows(matrix: Matrix) -> list[dict]:
    """Every cell of the matrix, one row each — including pairs never run
    (status ``none``). ``reference`` is the one the row's metrics were computed
    against; a row whose metrics predate the sample's current reference has
    ``metrics_stale`` and carries no metrics."""
    rows = []
    for s in matrix.samples:
        for col in matrix.columns:
            cell = matrix.cells.get((str(s.id), col["id"]))
            run = matrix.run_of_cell.get(cell.pk) if cell is not None else None
            params = col.get("params")
            if run is not None:
                params = next((c.get("params") for c in run.configs if c["id"] == col["id"]), params)
            scored = cell is not None and cell_is_scored(cell, s)
            m = (cell.metrics or {}) if scored else {}
            rows.append(
                {
                    "run": str(run.id) if run is not None else None,
                    "sample": str(s.id),
                    "sample_title": s.title,
                    "category": s.category,
                    "language": s.language,
                    "has_reference": s.has_reference,
                    "reference_version": s.reference_version,
                    "config": col["name"],
                    "config_id": col["id"],
                    "model": col["model"],
                    "params": params,
                    "status": cell.status if cell is not None else "none",
                    "reference": (cell.reference if scored else s.reference),
                    "metrics_stale": bool(
                        cell is not None
                        and cell.status == ResultStatus.DONE
                        and s.has_reference
                        and not scored
                    ),
                    "hypothesis": cell.hypothesis if cell is not None else "",
                    **{k: m.get(k) for k in _METRIC_KEYS},
                    "infer_ms": cell.infer_ms if cell is not None else None,
                    "duration": cell.duration if cell is not None else None,
                    "rtf": cell.rtf if cell is not None else None,
                    "audio_sha256": cell.audio_sha256 if cell is not None else s.audio_sha256,
                    "runtime": cell.runtime if cell is not None else {},
                    "normalization": m.get("normalization"),
                    "scored_at": cell.scored_at.isoformat()
                    if cell is not None and cell.scored_at and scored
                    else None,
                    "error": cell.error if cell is not None else "",
                }
            )
    return rows


def export_csv(matrix: Matrix) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=EXPORT_FIELDS)
    w.writeheader()
    for row in export_rows(matrix):
        w.writerow({k: (str(v) if isinstance(v, (dict, list)) else v) for k, v in row.items()})
    return buf.getvalue()
