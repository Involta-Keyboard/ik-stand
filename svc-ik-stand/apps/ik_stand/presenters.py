"""DAO → DTO for the speech benchmark API: the one place its DTOs are built.

Swap point ``IK_BENCH_PRESENTER``: a host replaces the whole presenter via
``STAPEL_SWAP``; views reach it only through :func:`get_bench_presenter`.
"""

from __future__ import annotations

from stapel_core.django.swappable import declare_swap, get_presenter

from . import bench
from .dto import (
    ColumnSummaryDTO,
    ConfigDTO,
    EngineModelDTO,
    MatrixCellDTO,
    MatrixDTO,
    RunDTO,
    SampleDTO,
    SkippedConfigDTO,
)
from .models import BenchConfig, BenchRun, BenchSample, ResultStatus

PRESENTER_KEY = "IK_BENCH_PRESENTER"
DEFAULT_PRESENTER = "apps.ik_stand.presenters.BenchPresenter"
declare_swap(PRESENTER_KEY, DEFAULT_PRESENTER)


class BenchPresenter:
    """Builds every response DTO of the benchmark API."""

    def sample(self, s: BenchSample) -> SampleDTO:
        return SampleDTO(
            id=str(s.id),
            title=s.title,
            reference=s.reference,
            has_reference=s.has_reference,
            reference_version=s.reference_version,
            reference_updated_at=s.reference_updated_at,
            category=s.category,
            language=s.language,
            entities=list(s.entities or []),
            audio_filename=s.audio_filename,
            audio_content_type=s.audio_content_type,
            audio_sha256=s.audio_sha256,
            audio_bytes=s.audio_bytes,
            audio_duration=s.audio_duration,
            source_filename=s.source_filename,
            source_content_type=s.source_content_type,
            source_bytes=s.source_bytes,
            created_at=s.created_at,
        )

    def column(
        self, snap: dict, *, active: bool, position: int, status: bench.EngineStatus | None
    ) -> ConfigDTO:
        a = (
            bench.availability(snap["model"], snap.get("params") or {}, status)
            if status is not None
            else None
        )
        return ConfigDTO(
            id=snap["id"],
            name=snap["name"],
            model=snap["model"],
            params=dict(snap.get("params") or {}),
            active=active,
            position=position,
            available=a.available if a else None,
            unavailable_reason=a.reason if a else "",
            unavailable_detail=a.detail if a else "",
            license=a.license if a else None,
            loaded=a.loaded if a else False,
        )

    def config(self, c: BenchConfig, status: bench.EngineStatus | None) -> ConfigDTO:
        return self.column(bench.config_snapshot(c), active=c.active, position=c.position, status=status)

    def run(self, run: BenchRun) -> RunDTO:
        cells = run.results.count()
        pending = run.results.filter(status=ResultStatus.PENDING).count()
        return RunDTO(
            id=str(run.id),
            title=run.title,
            configs=list(run.configs),
            skipped=[
                SkippedConfigDTO(
                    id=x.get("id", ""),
                    name=x.get("name", ""),
                    model=x.get("model", ""),
                    reason=x.get("reason", ""),
                    detail=x.get("detail", ""),
                )
                for x in (run.skipped or [])
            ],
            status=run.status,
            created_at=run.created_at,
            finished_at=run.finished_at,
            cells=cells,
            cells_done=cells - pending,
        )

    def matrix(self, m: bench.Matrix, status: bench.EngineStatus | None) -> MatrixDTO:
        by_sample = {str(s.id): s for s in m.samples}
        configs = {str(c.id): c for c in BenchConfig.objects.all()} if m.run is None else {}
        columns = []
        for i, col in enumerate(m.columns):
            live = configs.get(col["id"])
            columns.append(
                self.column(
                    col,
                    active=live.active if live else True,
                    position=live.position if live else i,
                    # A run's columns are what it measured; availability is a
                    # property of the configurations a new run would take.
                    status=status if m.run is None else None,
                )
            )
        cells, normalization = [], None
        for (sid, cid), c in m.cells.items():
            s = by_sample.get(sid)
            if s is None:
                continue
            scored = bench.cell_is_scored(c, s)
            if scored and normalization is None:
                normalization = c.metrics.get("normalization")
            cells.append(
                MatrixCellDTO(
                    sample_id=sid,
                    config_id=cid,
                    run_id=str(c.run_id),
                    status=c.status,
                    attempts=c.attempts,
                    hypothesis=c.hypothesis,
                    scored=scored,
                    metrics_stale=c.status == ResultStatus.DONE and s.has_reference and not scored,
                    metrics=dict(c.metrics or {}) if scored else {},
                    infer_ms=c.infer_ms,
                    rtf=c.rtf,
                    duration=c.duration,
                    error=c.error,
                    decoding=(c.runtime or {}).get("decoding"),
                )
            )
        return MatrixDTO(
            run=self.run(m.run) if m.run is not None else None,
            samples=[self.sample(s) for s in m.samples],
            columns=columns,
            cells=cells,
            summary=[ColumnSummaryDTO(**vars(x)) for x in bench.summarize(m)],
            normalization=normalization,
        )

    def engine_model(self, item: dict) -> EngineModelDTO:
        lic = item.get("license")
        return EngineModelDTO(
            id=str(item.get("id", "")),
            languages=list(item.get("languages") or []),
            loaded=bool(item.get("loaded")),
            error=item.get("error"),
            license=str(lic) if lic not in (None, "") else None,
            capabilities=dict(item.get("capabilities") or {}),
        )


def get_bench_presenter() -> type:
    return get_presenter(PRESENTER_KEY, default=DEFAULT_PRESENTER)
