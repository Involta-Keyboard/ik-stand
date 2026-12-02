"""Speech benchmark: runs, cells, references, availability, audio, API."""

import io
import json
import re
import struct
import subprocess
import wave
from datetime import datetime

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APIClient

from apps.ik_stand import audio as audio_mod
from apps.ik_stand import bench, samples
from apps.ik_stand.models import BenchConfig, BenchResult, BenchSample, ResultStatus, RunStatus

pytestmark = pytest.mark.django_db

REF = "Завтра встречаемся с Романом в офисе."


def make_wav(*, rate=8000, channels=2, seconds=0.5) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        frames = int(rate * seconds)
        w.writeframes(b"".join(struct.pack("<h", (i * 37) % 2000 - 1000) * channels for i in range(frames)))
    return buf.getvalue()


def make_webm() -> bytes:
    """What a browser's MediaRecorder sends: webm/opus."""
    return subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=0.7",
            "-ac",
            "2",
            "-ar",
            "48000",
            "-c:a",
            "libopus",
            "-f",
            "webm",
            "pipe:1",
        ],
        capture_output=True,
        check=True,
    ).stdout


class FakeEngine:
    """Answers like the engine: a hypothesis per model, a score per pair."""

    def __init__(self, hyps, fail_once=()):
        self.hyps, self.fail_once, self.calls, self.scored = hyps, set(fail_once), [], []
        self.score_down = False

    def transcribe(self, sample, config):
        self.calls.append(config["model"])
        if config["model"] in self.fail_once:
            self.fail_once.discard(config["model"])
            raise ConnectionError("engine down")
        return {
            "text": self.hyps[config["model"]],
            "duration": 2.0,
            "x_ik": {"infer_ms": 200.0, "rtf": 0.1, "audio_sha256": sample.audio_sha256, "runtime": {"r": 1}},
        }

    def score(self, ref, hyp, entities):
        if self.score_down:
            raise ConnectionError("score down")
        self.scored.append((ref, hyp))
        words = len(ref.split())
        wrong = sum(a != b for a, b in zip(ref.split(), hyp.split(), strict=False)) + abs(
            len(ref.split()) - len(hyp.split())
        )
        return {
            "normalization": "1",
            "wer": wrong / words,
            "cer": 0.0,
            "wer_cased": wrong / words,
            "case_acc": None,
            "punct_f1": None,
            "entity_acc": None,
            "ref_words": words,
            "diff": [],
        }


def status_serving(*models, form_fields=None, caps=None):
    return bench.EngineStatus(
        reachable=True,
        models={
            m: {
                "id": m,
                "loaded": caps is not None,
                "error": None,
                "license": "MIT",
                **({"capabilities": caps} if caps is not None else {}),
            }
            for m in models
        },
        form_fields=form_fields,
    )


@pytest.fixture
def engine(monkeypatch):
    fake = FakeEngine({"m-good": REF, "m-case": "Завтра встречаемся с романом в офисе."})
    monkeypatch.setattr(bench, "_transcribe", fake.transcribe)
    monkeypatch.setattr(bench, "_score", fake.score)
    monkeypatch.setattr(bench, "engine_status", lambda **kw: status_serving("m-good", "m-case"))
    return fake


def new_sample(reference=REF, title="names-1") -> BenchSample:
    return samples.create_sample(
        audio_file=SimpleUploadedFile("a.wav", make_wav(), content_type="audio/wav"),
        title=title,
        reference=reference,
    )


@pytest.fixture
def setup():
    BenchConfig.objects.all().delete()
    s = new_sample()
    good = BenchConfig.objects.create(name="Good", model="m-good")
    case = BenchConfig.objects.create(name="Case", model="m-case")
    return s, good, case


def drain():
    while bench.process_one():
        pass


def summary_by_name(matrix):
    return {c.name: c for c in bench.summarize(matrix)}


@pytest.fixture
def api():
    user = get_user_model().objects.create_user(username="b", email="b@example.com", password="pw-12345678")
    client = APIClient()
    client.force_authenticate(user=user)
    return client


# ── runs ────────────────────────────────────────────────────────────────


def test_run_is_the_full_matrix_and_fills_every_cell(engine, setup):
    s, good, case = setup
    run = bench.create_run(configs=[good, case], samples=[s])
    assert run.results.count() == 2
    drain()
    run.refresh_from_db()
    assert run.status == RunStatus.DONE
    by = summary_by_name(bench.build_matrix(run))
    assert by["Good"].wer == 0.0
    assert by["Case"].wer == pytest.approx(1 / 6, abs=1e-4)
    assert by["Good"].samples == 1 and by["Good"].latency_p50_ms == 200.0


def test_a_failed_cell_is_retried_from_its_checkpoint(engine, setup):
    s, good, case = setup
    engine.fail_once = {"m-case"}
    run = bench.create_run(configs=[good, case], samples=[s])
    drain()
    cell = BenchResult.objects.get(run=run, config_id=case.id)
    assert cell.status == ResultStatus.DONE and cell.attempts == 2
    assert engine.calls.count("m-good") == 1


def test_a_cell_that_keeps_failing_ends_failed_and_the_run_still_closes(engine, monkeypatch, setup):
    s, good, _ = setup
    monkeypatch.setattr(bench, "_transcribe", lambda *a: (_ for _ in ()).throw(ConnectionError("down")))
    run = bench.create_run(configs=[good], samples=[s])
    drain()
    run.refresh_from_db()
    cell = run.results.get()
    assert cell.status == ResultStatus.FAILED and cell.attempts == bench.MAX_ATTEMPTS
    assert run.status == RunStatus.FAILED and "down" in cell.error


def test_editing_a_config_does_not_rewrite_an_old_run(engine, setup):
    s, good, _ = setup
    run = bench.create_run(configs=[good], samples=[s])
    good.model = "m-case"
    good.save()
    drain()
    assert run.results.get().hypothesis == REF


# ── references ──────────────────────────────────────────────────────────


def test_a_sample_without_reference_is_transcribed_and_shows_no_metrics(engine, setup):
    _s, good, _ = setup
    bare = new_sample(reference="", title="dictated")
    assert not bare.has_reference
    run = bench.create_run(configs=[good], samples=[bare])
    drain()
    cell = run.results.get()
    assert cell.status == ResultStatus.DONE and cell.hypothesis == REF
    assert cell.metrics == {} and engine.scored == []
    matrix = bench.build_matrix(run)
    assert not bench.cell_is_scored(cell, bare)
    col = summary_by_name(matrix)["Good"]
    assert col.samples == 0 and col.no_reference == 1 and col.wer is None
    assert col.latency_p50_ms == 200.0  # latency does not need a reference
    row = bench.export_rows(matrix)[0]
    assert row["has_reference"] is False and row["wer"] is None and row["hypothesis"] == REF


def test_editing_the_reference_rescores_without_transcribing_again(engine, setup, api):
    s, _good, case = setup
    bench.create_run(configs=[case], samples=[s])
    drain()
    cell = BenchResult.objects.get()
    assert cell.metrics["wer"] == pytest.approx(1 / 6, abs=1e-4) and cell.reference_version == 1
    calls = list(engine.calls)
    new_ref = "Завтра встречаемся с романом в офисе."
    r = api.patch(f"/ik-stand/api/bench/samples/{s.id}", {"reference": new_ref}, format="json")
    assert r.status_code == 200, r.content
    assert r.json()["reference_version"] == 2
    cell.refresh_from_db()
    assert engine.calls == calls  # no new transcription
    assert cell.hypothesis == "Завтра встречаемся с романом в офисе."
    assert cell.reference == new_ref and cell.reference_version == 2 and cell.metrics["wer"] == 0.0
    assert cell.scored_at is not None
    m = api.get("/ik-stand/api/bench/matrix").json()
    shown = next(c for c in m["cells"] if c["sample_id"] == str(s.id))
    assert shown["scored"] is True and shown["metrics"]["wer"] == 0.0
    assert next(x for x in m["samples"] if x["id"] == str(s.id))["reference"] == new_ref


def test_a_rescore_the_request_could_not_do_is_hidden_then_done_by_the_worker(engine, setup):
    s, good, _ = setup
    bench.create_run(configs=[good], samples=[s])
    drain()
    engine.score_down = True
    assert samples.update_sample(s, {"reference": "Совсем другой эталон."}) == (0, 1)
    matrix = bench.build_matrix()
    cell = matrix.cells[(str(s.id), str(good.id))]
    # metrics against the old reference are never shown next to the new one
    assert not bench.cell_is_scored(cell, s)
    assert summary_by_name(matrix)["Good"].stale == 1
    row = next(x for x in bench.export_rows(matrix) if x["config"] == "Good")
    assert row["metrics_stale"] is True and row["wer"] is None
    engine.score_down = False
    drain()
    cell.refresh_from_db()
    assert cell.reference == "Совсем другой эталон." and cell.reference_version == 2


def test_adding_a_reference_later_scores_the_reference_less_cells(engine, setup):
    _s, good, _ = setup
    bare = new_sample(reference="", title="dictated")
    bench.create_run(configs=[good], samples=[bare])
    drain()
    samples.update_sample(bare, {"reference": REF})
    cell = BenchResult.objects.get(sample=bare)
    assert cell.metrics["wer"] == 0.0 and bench.cell_is_scored(cell, bare)


# ── availability ────────────────────────────────────────────────────────


def test_a_run_skips_what_the_engine_does_not_serve_with_the_reason(engine, monkeypatch, setup):
    s, good, _ = setup
    missing = BenchConfig.objects.create(name="Missing", model="m-missing")
    beam = BenchConfig.objects.create(
        name="Beam", model="m-good-2", params={"decoding": "modified_beam_search", "hotwords": ""}
    )
    nohot = BenchConfig.objects.create(name="NoHot", model="m-plain", params={"hotwords": "Роман"})
    status = status_serving("m-good", "m-good-2", form_fields={"file", "model", "language", "hotwords"})
    status.models["m-plain"] = {
        "id": "m-plain",
        "loaded": True,
        "error": None,
        "capabilities": {"hotwords": False, "beam": False},
    }
    run = bench.create_run(configs=[good, missing, beam, nohot], samples=[s], status=status)
    assert [c["name"] for c in run.configs] == ["Good"]
    reasons = {x["name"]: (x["reason"], x["detail"]) for x in run.skipped}
    assert reasons == {
        "Missing": (bench.REASON_NOT_SERVED, "m-missing"),
        "Beam": (bench.REASON_PARAM_NOT_ACCEPTED, "decoding"),
        "NoHot": (bench.REASON_CAPABILITY_MISSING, "hotwords"),
    }
    assert run.results.count() == 1
    drain()
    assert engine.calls == ["m-good"]


def test_an_unreachable_engine_skips_nothing(engine, setup):
    s, good, case = setup
    run = bench.create_run(
        configs=[good, case], samples=[s], status=bench.EngineStatus(reachable=False, error="ConnectionError")
    )
    assert len(run.configs) == 2 and run.skipped == []


def test_nothing_runnable_is_refused(engine, setup):
    s, _good, _ = setup
    ghost = BenchConfig.objects.create(name="Ghost", model="m-ghost")
    with pytest.raises(bench.RunRefused):
        bench.create_run(configs=[ghost], samples=[s])


def test_config_list_reports_availability_and_licence(engine, api):
    BenchConfig.objects.all().delete()
    BenchConfig.objects.create(name="Good", model="m-good")
    BenchConfig.objects.create(name="Ghost", model="m-ghost")
    body = {c["name"]: c for c in api.get("/ik-stand/api/bench/configs").json()}
    assert body["Good"]["available"] is True and body["Good"]["license"] == "MIT"
    assert body["Ghost"]["available"] is False and body["Ghost"]["unavailable_reason"] == "model_not_served"


def test_seeded_columns_cover_the_main_open_models():
    models = set(BenchConfig.objects.values_list("model", flat=True))
    assert {
        "gigaam-v4-e2e-rnnt",
        "gigaam-v3-e2e-rnnt-sherpa",
        "parakeet-tdt-0.6b-v3-sherpa",
        "futo-whisper-base-acft",
        "futo-whisper-small-acft",
        "gigaam-v3-e2e-rnnt",
        "gigaam-v3-e2e-ctc",
        "gigaam-v3-rnnt",
        "parakeet-tdt-0.6b-v3",
        "whisper-small",
        "whisper-large-v3-turbo",
        "t-one",
    } <= models
    beam = BenchConfig.objects.get(model="gigaam-v4-e2e-rnnt", params__decoding="modified_beam_search")
    assert beam.params == {"decoding": "modified_beam_search", "hotwords": ""}


# ── audio ───────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "name,ctype,make",
    [
        ("clip.wav", "audio/wav", lambda: make_wav(rate=8000, channels=2)),
        ("dictation.webm", "audio/webm;codecs=opus", make_webm),
    ],
)
def test_any_input_is_stored_as_wav_16k_mono(api, name, ctype, make):
    raw = make()
    r = api.post(
        "/ik-stand/api/bench/samples",
        {
            "title": "t",
            "audio_file": SimpleUploadedFile(name, raw, content_type=ctype),
        },
        format="multipart",
    )
    assert r.status_code == 201, r.content
    body = r.json()
    stored = api.get(f"/ik-stand/api/bench/samples/{body['id']}/audio")
    data = b"".join(stored.streaming_content) if stored.streaming else stored.content
    assert stored["Content-Type"] == "audio/wav"
    assert data[:4] == b"RIFF" and data[8:12] == b"WAVE"
    rate, channels, bits, size = audio_mod.wav_info(data)
    assert (rate, channels, bits) == (16000, 1, 16) and size > 0
    # the fmt chunk itself, byte for byte: PCM, 1 channel, 16000 Hz, 16 bit
    fmt = data.index(b"fmt ")
    assert struct.unpack("<HHIIHH", data[fmt + 8 : fmt + 24]) == (1, 1, 16000, 32000, 2, 16)
    assert body["audio_sha256"] == audio_mod.sha256(data) and body["audio_bytes"] == len(data)
    assert body["source_filename"] == name and ctype.startswith(body["source_content_type"])
    assert body["source_bytes"] == len(raw) and body["audio_filename"].endswith(".wav")
    # deterministic: the same input stores the same bytes
    assert audio_mod.to_wav16k_mono(raw).data == data


def test_undecodable_audio_is_refused(api):
    r = api.post(
        "/ik-stand/api/bench/samples",
        {
            "audio_file": SimpleUploadedFile("x.wav", b"not audio at all", content_type="audio/wav"),
        },
        format="multipart",
    )
    assert r.status_code == 400
    assert BenchSample.objects.count() == 0


# ── API ─────────────────────────────────────────────────────────────────


def test_empty_title_becomes_the_submission_time(api, engine):
    before = timezone.localtime()
    r = api.post(
        "/ik-stand/api/bench/samples",
        {
            "title": "  ",
            "audio_file": SimpleUploadedFile("a.wav", make_wav(), content_type="audio/wav"),
        },
        format="multipart",
    )
    assert r.status_code == 201, r.content
    title = r.json()["title"]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", title)
    stamp = timezone.make_aware(datetime.strptime(title, "%Y-%m-%d %H:%M:%S"))
    assert abs((stamp - before).total_seconds()) < 5
    assert r.json()["has_reference"] is False and r.json()["reference"] == ""


def test_upload_and_transcribe_fills_the_row(api, engine):
    BenchConfig.objects.all().delete()
    good = BenchConfig.objects.create(name="Good", model="m-good")
    BenchConfig.objects.create(name="Ghost", model="m-ghost")
    BenchConfig.objects.create(name="Off", model="m-case", active=False)
    r = api.post(
        "/ik-stand/api/bench/samples",
        {
            "title": "001",
            "reference": REF,
            "category": "names",
            "language": "ru",
            "entities": json.dumps(["Романом"]),
            "transcribe": "true",
            "audio_file": SimpleUploadedFile("001.wav", make_wav(), content_type="audio/wav"),
        },
        format="multipart",
    )
    assert r.status_code == 201, r.content
    assert r.json()["entities"] == ["Романом"]
    sid = r.json()["id"]
    drain()
    m = api.get("/ik-stand/api/bench/matrix").json()
    assert sorted(c["name"] for c in m["columns"]) == ["Ghost", "Good"]  # inactive "Off" not shown
    ghost = next(c for c in m["columns"] if c["name"] == "Ghost")
    assert ghost["available"] is False
    cells = [c for c in m["cells"] if c["sample_id"] == sid]
    assert [(c["config_id"], c["status"]) for c in cells] == [(str(good.id), "done")]
    assert next(x for x in m["summary"] if x["name"] == "Good")["wer"] == 0.0
    runs = api.get("/ik-stand/api/bench/runs").json()
    assert runs[0]["skipped"][0]["reason"] == "model_not_served"
    # the quick action on an existing sample
    r = api.post(f"/ik-stand/api/bench/samples/{sid}/transcribe")
    assert r.status_code == 201 and r.json()["cells"] == 1


def test_matrix_export_has_every_cell_title_and_reference_flag(api, engine, setup):
    s, good, case = setup
    bare = new_sample(reference="", title="bare")
    run = bench.create_run(configs=[good], samples=[s, bare])
    drain()
    text = api.get(f"/ik-stand/api/bench/matrix/export?run={run.id}&file=csv").content.decode()
    header = text.splitlines()[0].split(",")
    assert {"sample_title", "reference", "has_reference", "hypothesis", "wer"} <= set(header)
    assert len(text.splitlines()) == 3
    body = json.loads(api.get("/ik-stand/api/bench/matrix/export").content)
    # latest view: 2 samples x 2 active columns, the never-run pairs included
    assert len(body["cells"]) == 4
    assert {(x["sample_title"], x["config"], x["status"]) for x in body["cells"]} == {
        ("names-1", "Good", "done"),
        ("names-1", "Case", "none"),
        ("bare", "Good", "done"),
        ("bare", "Case", "none"),
    }
    assert {x["sample_title"]: x["has_reference"] for x in body["cells"]} == {
        "names-1": True,
        "bare": False,
    }


def test_api_refuses_a_guest():
    assert APIClient().get("/ik-stand/api/bench/runs").status_code in (401, 403)


def test_unknown_config_params_are_refused(api):
    r = api.post(
        "/ik-stand/api/bench/configs",
        {"name": "X", "model": "m", "params": {"temperature": 1}},
        format="json",
    )
    assert r.status_code == 400


def test_import_manifest_is_idempotent(tmp_path):
    from django.core.management import call_command

    (tmp_path / "audio").mkdir()
    (tmp_path / "audio" / "001.wav").write_bytes(make_wav())
    (tmp_path / "manifest.jsonl").write_text(
        json.dumps(
            {
                "id": "001",
                "audio": "audio/001.wav",
                "reference": REF,
                "language": "ru",
                "category": "names",
                "entities": ["Романом"],
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    call_command("ik_bench_import", str(tmp_path / "manifest.jsonl"))
    call_command("ik_bench_import", str(tmp_path / "manifest.jsonl"))
    s = BenchSample.objects.get()
    assert s.category == "names" and s.entities == ["Романом"]
    assert audio_mod.wav_info(bytes(s.audio))[:2] == (16000, 1)


# ── what reaches the engine ─────────────────────────────────────────────


def test_config_params_are_forwarded_as_engine_form_fields(monkeypatch, settings):
    """The beam column is real only if its params reach the engine's form."""
    settings.IK_BENCH = {**settings.IK_BENCH, "ENGINE_URL": "http://engine:8090/v1"}
    s = new_sample()
    sent = {}

    class Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"text": "x", "x_ik": {}}

    def post(url, **kw):
        sent.update(url=url, data=kw["data"], files=kw["files"])
        return Resp()

    monkeypatch.setattr(bench.requests, "post", post)
    params = {
        "decoding": "modified_beam_search",
        "hotwords": "GitHub,Involta",
        "beam_size": 8,
        "prompt": "",
        "language": "ru",
    }
    bench._transcribe(s, {"model": "gigaam-v4-e2e-rnnt", "params": params})
    assert sent["url"] == "http://engine:8090/v1/audio/transcriptions"
    assert sent["data"] == {
        "model": "gigaam-v4-e2e-rnnt",
        "response_format": "verbose_json",
        "language": "ru",
        "decoding": "modified_beam_search",
        "hotwords": "GitHub,Involta",
        "beam_size": 8,
    }  # an empty prompt is not sent
    assert set(bench.PARAM_KEYS) == {"language", "beam_size", "decoding", "prompt", "hotwords"}


def test_cell_records_the_decoder_the_engine_ran(engine, monkeypatch, setup, api):
    s, good, _case = setup
    decoding = {"method": "modified_beam_search", "beam": 4, "hotwords": 0}
    real = engine.transcribe

    def with_decoding(sample, config):
        out = real(sample, config)
        out["x_ik"]["decoding"] = decoding
        return out

    monkeypatch.setattr(bench, "_transcribe", with_decoding)
    bench.create_run(configs=[good], samples=[s])
    drain()
    cell = BenchResult.objects.get(config_id=good.id)
    assert cell.runtime == {"r": 1, "decoding": decoding}
    body = api.get("/ik-stand/api/bench/matrix").json()
    data = body.get("data", body)
    assert [c["decoding"] for c in data["cells"]] == [decoding]
