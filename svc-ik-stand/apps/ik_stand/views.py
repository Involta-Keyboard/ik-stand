"""Speech benchmark API under /ik-stand/api/bench/…

Samples (audio + optional reference), configurations (engine model + decode
options, with the engine's availability), runs, the matrix, and the engine's
model list for the configuration editor. Any member of this private stand
may use it.
"""

import json
import uuid

from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.views import APIView
from stapel_core.django.api.errors import StapelErrorResponse, StapelResponse
from stapel_core.django.api.permissions import HasWorkspaceMandateIfScoped
from stapel_core.flows import flow_step

from . import audio as audio_mod
from . import bench, samples
from .errors import (
    ERR_400_AUDIO_UNDECODABLE,
    ERR_400_NOTHING_AVAILABLE,
    ERR_400_RUN_EMPTY,
    ERR_404_CONFIG_NOT_FOUND,
    ERR_404_RUN_NOT_FOUND,
    ERR_404_SAMPLE_NOT_FOUND,
    ERR_502_ENGINE_UNREACHABLE,
)
from .flows import BENCH_CONFIGS, BENCH_MATRIX, BENCH_SAMPLES
from .models import BenchConfig, BenchRun, BenchSample
from .presenters import get_bench_presenter
from .serializers import (
    ConfigSerializer,
    ConfigWriteSerializer,
    CreateRunSerializer,
    EngineModelSerializer,
    MatrixSerializer,
    RunSerializer,
    SampleCreateSerializer,
    SampleSerializer,
    SampleUpdateSerializer,
)

TAGS = ["Benchmark"]
_RUN_PARAM = OpenApiParameter(
    "run",
    OpenApiTypes.UUID,
    required=False,
    description="Show this run; omitted = the latest cell of every pair.",
)
_FILE_PARAM = OpenApiParameter("file", OpenApiTypes.STR, required=False, enum=["json", "csv"])


def _presenter():
    return get_bench_presenter()()


def _sample(pk):
    return BenchSample.objects.defer("audio").filter(pk=pk).first()


def _run_refused(exc: bench.RunRefused):
    return StapelErrorResponse(
        400, ERR_400_NOTHING_AVAILABLE if exc.code == "nothing_available" else ERR_400_RUN_EMPTY
    )


class _Member(APIView):
    permission_classes = [HasWorkspaceMandateIfScoped]


# ── samples ─────────────────────────────────────────────────────────────


class SampleListView(_Member):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    @extend_schema(tags=TAGS, responses={200: SampleSerializer(many=True)})
    @flow_step(BENCH_SAMPLES, order=1, note="List the samples (rows of the matrix).")
    def get(self, request):
        p = _presenter()
        return StapelResponse(
            SampleSerializer([p.sample(s) for s in BenchSample.objects.defer("audio")], many=True)
        )

    @extend_schema(tags=TAGS, request=SampleCreateSerializer, responses={201: SampleSerializer})
    @flow_step(
        BENCH_SAMPLES,
        order=2,
        note="Add a sample: upload or dictation, stored as WAV 16 kHz mono; "
        "transcribe=true also starts a run of it with every active configuration.",
    )
    def post(self, request):
        body = SampleCreateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = dict(body.validated_data)
        transcribe = data.pop("transcribe", False)
        try:
            sample = samples.create_sample(user=request.user, **data)
        except audio_mod.AudioConversionError as exc:
            return StapelErrorResponse(400, ERR_400_AUDIO_UNDECODABLE, params={"detail": str(exc)})
        if transcribe:
            try:
                bench.create_run(
                    configs=list(BenchConfig.objects.filter(active=True)),
                    samples=[sample],
                    user=request.user,
                    title=sample.title,
                )
            except bench.RunRefused:
                pass  # the sample is stored; the matrix says why nothing runs
        return StapelResponse(SampleSerializer(_presenter().sample(sample)), status=201)


class SampleDetailView(_Member):
    @extend_schema(tags=TAGS, responses={200: SampleSerializer})
    @flow_step(BENCH_SAMPLES, order=3, note="Read one sample.")
    def get(self, request, pk):
        sample = _sample(pk)
        if sample is None:
            return StapelErrorResponse(404, ERR_404_SAMPLE_NOT_FOUND)
        return StapelResponse(SampleSerializer(_presenter().sample(sample)))

    @extend_schema(tags=TAGS, request=SampleUpdateSerializer, responses={200: SampleSerializer})
    @flow_step(
        BENCH_SAMPLES, order=4, note="Edit a sample; a new reference re-scores its cells, hypotheses kept."
    )
    def patch(self, request, pk):
        sample = _sample(pk)
        if sample is None:
            return StapelErrorResponse(404, ERR_404_SAMPLE_NOT_FOUND)
        body = SampleUpdateSerializer(data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        samples.update_sample(sample, dict(body.validated_data))
        return StapelResponse(SampleSerializer(_presenter().sample(sample)))

    @extend_schema(tags=TAGS, responses={204: None})
    @flow_step(BENCH_SAMPLES, order=6, note="Delete a sample and its cells.")
    def delete(self, request, pk):
        deleted, _ = BenchSample.objects.filter(pk=pk).delete()
        if not deleted:
            return StapelErrorResponse(404, ERR_404_SAMPLE_NOT_FOUND)
        return StapelResponse(status=204)


class SampleAudioView(_Member):
    @extend_schema(tags=TAGS, responses={(200, "audio/wav"): OpenApiTypes.BINARY})
    @flow_step(BENCH_SAMPLES, order=5, note="Play the stored audio (WAV 16 kHz mono).")
    def get(self, request, pk):
        sample = BenchSample.objects.filter(pk=pk).first()
        if sample is None:
            return StapelErrorResponse(404, ERR_404_SAMPLE_NOT_FOUND)
        resp = HttpResponse(bytes(sample.audio), content_type=sample.audio_content_type)
        resp["Content-Disposition"] = f'inline; filename="{sample.audio_filename}"'
        resp["Cache-Control"] = "private, max-age=3600"
        return resp


class SampleTranscribeView(_Member):
    @extend_schema(tags=TAGS, request=None, responses={201: RunSerializer})
    @flow_step(
        BENCH_MATRIX, order=2, note="Transcribe one sample with every active configuration the engine serves."
    )
    def post(self, request, pk):
        sample = _sample(pk)
        if sample is None:
            return StapelErrorResponse(404, ERR_404_SAMPLE_NOT_FOUND)
        try:
            run = bench.create_run(
                configs=list(BenchConfig.objects.filter(active=True)),
                samples=[sample],
                user=request.user,
                title=sample.title,
            )
        except bench.RunRefused as exc:
            return _run_refused(exc)
        return StapelResponse(RunSerializer(_presenter().run(run)), status=201)


# ── configurations ──────────────────────────────────────────────────────


class ConfigListView(_Member):
    @extend_schema(tags=TAGS, responses={200: ConfigSerializer(many=True)})
    @flow_step(BENCH_CONFIGS, order=1, note="List configurations with the engine's availability and licence.")
    def get(self, request):
        p, status = _presenter(), bench.engine_status()
        return StapelResponse(
            ConfigSerializer([p.config(c, status) for c in BenchConfig.objects.all()], many=True)
        )

    @extend_schema(tags=TAGS, request=ConfigWriteSerializer, responses={201: ConfigSerializer})
    @flow_step(BENCH_CONFIGS, order=2, note="Add a configuration.")
    def post(self, request):
        body = ConfigWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        config = body.save()
        return StapelResponse(
            ConfigSerializer(_presenter().config(config, bench.engine_status())), status=201
        )


class ConfigDetailView(_Member):
    @extend_schema(tags=TAGS, request=ConfigWriteSerializer, responses={200: ConfigSerializer})
    @flow_step(BENCH_CONFIGS, order=3, note="Edit or switch a configuration on/off.")
    def patch(self, request, pk):
        config = BenchConfig.objects.filter(pk=pk).first()
        if config is None:
            return StapelErrorResponse(404, ERR_404_CONFIG_NOT_FOUND)
        body = ConfigWriteSerializer(config, data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        config = body.save()
        return StapelResponse(ConfigSerializer(_presenter().config(config, bench.engine_status())))

    @extend_schema(tags=TAGS, responses={204: None})
    @flow_step(BENCH_CONFIGS, order=4, note="Delete a configuration (runs keep their snapshot).")
    def delete(self, request, pk):
        deleted, _ = BenchConfig.objects.filter(pk=pk).delete()
        if not deleted:
            return StapelErrorResponse(404, ERR_404_CONFIG_NOT_FOUND)
        return StapelResponse(status=204)


class EngineModelsView(_Member):
    @extend_schema(tags=TAGS, responses={200: EngineModelSerializer(many=True)})
    @flow_step(BENCH_CONFIGS, order=5, note="Models the engine serves, for the configuration editor.")
    def get(self, request):
        try:
            items = bench.engine_models()
        except Exception as exc:
            return StapelErrorResponse(502, ERR_502_ENGINE_UNREACHABLE, params={"detail": str(exc)[:300]})
        p = _presenter()
        return StapelResponse(EngineModelSerializer([p.engine_model(m) for m in items], many=True))


# ── runs and the matrix ─────────────────────────────────────────────────


class RunListView(_Member):
    @extend_schema(tags=TAGS, responses={200: RunSerializer(many=True)})
    @flow_step(BENCH_MATRIX, order=3, note="List runs, newest first.")
    def get(self, request):
        p = _presenter()
        return StapelResponse(RunSerializer([p.run(r) for r in BenchRun.objects.all()], many=True))

    @extend_schema(tags=TAGS, request=CreateRunSerializer, responses={201: RunSerializer})
    @flow_step(
        BENCH_MATRIX,
        order=1,
        note="Start a run: chosen (default: all) samples x active configurations; "
        "those the engine cannot run are skipped with the reason.",
    )
    def post(self, request):
        body = CreateRunSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        v = body.validated_data
        configs = (
            BenchConfig.objects.filter(pk__in=v["config_ids"])
            if v.get("config_ids")
            else BenchConfig.objects.filter(active=True)
        )
        rows = BenchSample.objects.defer("audio")
        if v.get("sample_ids"):
            rows = rows.filter(pk__in=v["sample_ids"])
        try:
            run = bench.create_run(
                configs=list(configs), samples=list(rows), user=request.user, title=v.get("title", "")
            )
        except bench.RunRefused as exc:
            return _run_refused(exc)
        return StapelResponse(RunSerializer(_presenter().run(run)), status=201)


class RunDetailView(_Member):
    @extend_schema(tags=TAGS, responses={200: RunSerializer})
    @flow_step(BENCH_MATRIX, order=4, note="Read one run's progress.")
    def get(self, request, pk):
        run = BenchRun.objects.filter(pk=pk).first()
        if run is None:
            return StapelErrorResponse(404, ERR_404_RUN_NOT_FOUND)
        return StapelResponse(RunSerializer(_presenter().run(run)))

    @extend_schema(tags=TAGS, responses={204: None})
    @flow_step(BENCH_MATRIX, order=7, note="Delete a run and its cells.")
    def delete(self, request, pk):
        deleted, _ = BenchRun.objects.filter(pk=pk).delete()
        if not deleted:
            return StapelErrorResponse(404, ERR_404_RUN_NOT_FOUND)
        return StapelResponse(status=204)


def _matrix_for(request):
    run_id = request.query_params.get("run")
    if not run_id:
        return bench.build_matrix(None), None
    run = BenchRun.objects.filter(pk=run_id).first() if _is_uuid(run_id) else None
    if run is None:
        return None, StapelErrorResponse(404, ERR_404_RUN_NOT_FOUND)
    return bench.build_matrix(run), None


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(value)
    except ValueError:
        return False
    return True


class MatrixView(_Member):
    @extend_schema(tags=TAGS, parameters=[_RUN_PARAM], responses={200: MatrixSerializer})
    @flow_step(BENCH_MATRIX, order=5, note="The matrix: samples x configurations, cells, per-column summary.")
    def get(self, request):
        matrix, err = _matrix_for(request)
        if err is not None:
            return err
        status = bench.engine_status() if matrix.run is None else None
        return StapelResponse(MatrixSerializer(_presenter().matrix(matrix, status)))


class MatrixExportView(_Member):
    @extend_schema(
        tags=TAGS,
        parameters=[_RUN_PARAM, _FILE_PARAM],
        responses={(200, "application/json"): OpenApiTypes.OBJECT, (200, "text/csv"): OpenApiTypes.STR},
    )
    @flow_step(BENCH_MATRIX, order=6, note="Export every cell of the matrix as JSON or CSV.")
    def get(self, request):
        matrix, err = _matrix_for(request)
        if err is not None:
            return err
        stamp = timezone.localtime(matrix.run.created_at if matrix.run else timezone.now()).strftime(
            "%Y%m%d-%H%M%S"
        )
        name = f"bench-{'run-' if matrix.run else 'matrix-'}{stamp}"
        if request.query_params.get("file") == "csv":
            resp = HttpResponse(bench.export_csv(matrix), content_type="text/csv; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="{name}.csv"'
            return resp
        dto = _presenter().matrix(matrix, None)
        payload = {
            "run": RunSerializer(dto.run).data if dto.run else None,
            "summary": MatrixSerializer(dto).data["summary"],
            "samples": MatrixSerializer(dto).data["samples"],
            "cells": bench.export_rows(matrix),
        }
        resp = HttpResponse(
            json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            content_type="application/json; charset=utf-8",
        )
        resp["Content-Disposition"] = f'attachment; filename="{name}.json"'
        return resp
