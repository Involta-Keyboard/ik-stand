"""Response shapes of the speech benchmark API (built only by presenters.py)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class SampleDTO:
    """One benchmark sample: stored audio (WAV 16 kHz mono) and its reference.

    Attributes:
        id: Sample id.
        title: Display name; the submission time when it was left empty.
        reference: Reference transcript; empty when not given yet.
        has_reference: Whether a reference is given.
        reference_version: Bumped on every reference edit.
        reference_updated_at: When the reference last changed.
        category: Dataset mix bucket (spec p.13).
        language: ru | en | mixed.
        entities: Strings the hypothesis must contain verbatim.
        audio_filename: Name of the stored WAV.
        audio_content_type: Content type of the stored audio (audio/wav).
        audio_sha256: sha256 of the stored audio bytes.
        audio_bytes: Size of the stored audio.
        audio_duration: Seconds of audio.
        source_filename: Filename as uploaded or recorded.
        source_content_type: Content type as uploaded or recorded.
        source_bytes: Size as uploaded or recorded.
        created_at: When the sample was added.
    """

    id: str
    title: str
    reference: str
    has_reference: bool
    reference_version: int
    reference_updated_at: datetime | None
    category: str
    language: str
    entities: list[str]
    audio_filename: str
    audio_content_type: str
    audio_sha256: str
    audio_bytes: int
    audio_duration: float | None
    source_filename: str
    source_content_type: str
    source_bytes: int | None
    created_at: datetime


@dataclass
class ConfigDTO:
    """A matrix column: an engine model, its decode options, and whether the
    engine can run it right now.

    Attributes:
        id: Configuration id.
        name: Column title.
        model: Engine model id.
        params: Engine form fields (language, beam_size, decoding, prompt, hotwords).
        active: Included in new runs.
        position: Column order.
        available: The engine serves it with these params; null when the engine could not be asked.
        unavailable_reason: engine_unreachable | model_not_served | model_error |
            param_not_accepted | capability_missing.
        unavailable_detail: What exactly (the error, the parameter, the capability).
        license: The model's licence as the engine reports it.
        loaded: The model is loaded in the engine.
    """

    id: str
    name: str
    model: str
    params: dict[str, Any]
    active: bool
    position: int
    available: bool | None
    unavailable_reason: str
    unavailable_detail: str
    license: str | None
    loaded: bool


@dataclass
class SkippedConfigDTO:
    """A configuration a run left out because the engine could not run it.

    Attributes:
        id: Configuration id.
        name: Column title.
        model: Engine model id.
        reason: Why (same codes as ConfigDTO.unavailable_reason).
        detail: What exactly.
    """

    id: str
    name: str
    model: str
    reason: str
    detail: str


@dataclass
class RunDTO:
    """A run: samples × configurations frozen at creation.

    Attributes:
        id: Run id.
        title: Optional label.
        configs: Configuration snapshots the run measures.
        skipped: Configurations left out, with the reason.
        status: queued | running | done | failed.
        created_at: When the run was created.
        finished_at: When its last cell finished.
        cells: Number of cells.
        cells_done: Cells no longer pending.
    """

    id: str
    title: str
    configs: list[dict[str, Any]]
    skipped: list[SkippedConfigDTO]
    status: str
    created_at: datetime
    finished_at: datetime | None
    cells: int
    cells_done: int


@dataclass
class MatrixCellDTO:
    """One crossing of a sample and a configuration.

    Attributes:
        sample_id: Row.
        config_id: Column.
        run_id: The run the cell belongs to.
        status: pending | done | failed.
        attempts: Transcription attempts.
        hypothesis: Engine output.
        scored: The metrics below were computed against the reference the row shows.
        metrics_stale: Finished, the sample has a reference, but the cell awaits a re-score.
        metrics: Engine /v1/score output (wer, cer, …, diff); empty unless scored.
        infer_ms: Inference time, ms (server).
        rtf: Real-time factor (server).
        duration: Audio seconds.
        error: Last failure.
        decoding: Decoder the engine reports it ran (method, beam, hotwords); None if unreported.
    """

    sample_id: str
    config_id: str
    run_id: str
    status: str
    attempts: int
    hypothesis: str
    scored: bool
    metrics_stale: bool
    metrics: dict[str, Any]
    infer_ms: float | None
    rtf: float | None
    duration: float | None
    error: str
    decoding: dict[str, Any] | None = None


@dataclass
class ColumnSummaryDTO:
    """Per-configuration aggregates over cells scored against the shown reference.

    Attributes:
        config_id: Column.
        name: Column title.
        model: Engine model id.
        samples: Cells counted in the metrics.
        failed: Failed cells.
        pending: Cells still pending.
        no_reference: Finished cells left out: their sample has no reference.
        stale: Finished cells left out: awaiting a re-score after a reference edit.
        wer: Corpus WER (word-weighted).
        cer: Mean CER.
        wer_cased: Mean case-sensitive WER.
        case_acc: Mean case accuracy.
        punct_f1: Mean punctuation F1.
        entity_acc: Mean entity accuracy.
        rtf: Real-time factor over finished cells (server).
        latency_p50_ms: Median inference time (server).
        latency_p95_ms: 95th percentile inference time (server).
    """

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


@dataclass
class MatrixDTO:
    """The benchmark matrix: rows = samples, columns = configurations.

    Attributes:
        run: The run shown; null = the latest cell of every pair across runs.
        samples: Rows.
        columns: Columns.
        cells: Crossings that have a cell.
        summary: One aggregate per column.
        normalization: Engine normalisation version of the metrics shown.
    """

    run: RunDTO | None
    samples: list[SampleDTO]
    columns: list[ConfigDTO]
    cells: list[MatrixCellDTO]
    summary: list[ColumnSummaryDTO]
    normalization: str | None = None


@dataclass
class EngineModelDTO:
    """A model the engine serves, as ``GET /v1/models`` describes it.

    Attributes:
        id: Engine model id.
        languages: Languages it handles.
        loaded: Loaded in memory.
        error: Load error, if any.
        license: Licence, when the engine reports one.
        capabilities: beam / hotwords / prompt / … (known once loaded).
    """

    id: str
    languages: list[str] = field(default_factory=list)
    loaded: bool = False
    error: str | None = None
    license: str | None = None
    capabilities: dict[str, Any] = field(default_factory=dict)
