"""Speech benchmark (spec p.13): samples, configurations, runs.

A run is the matrix samples × configurations frozen at creation: one
``BenchResult`` row per cell, each a checkpoint the worker fills and keeps, so
a stopped worker resumes at the first unfinished cell instead of re-paying
for finished ones.

Audio lives in the row (``BenchSample.audio``): the corpus is 20 short clips
now and 100–200 later, it must stay byte-identical for reproducibility (the
report cites its sha256), and keeping it next to its reference means a sample
cannot lose its audio to a storage reconfiguration. Whatever arrives (an
upload, a browser dictation in webm/opus) is converted once, deterministically,
to WAV PCM 16 kHz mono (``audio.to_wav16k_mono``); the row keeps those bytes,
their sha256, and the original filename and content type as metadata.

A reference is optional: a dictated clip can be transcribed now and given its
reference later. Editing a reference bumps ``reference_version`` and re-scores
every finished cell of that sample through the engine without transcribing
again (``bench.rescore_sample``). The cell's ``reference`` snapshot is the
reference its metrics were computed against, and it moves together with the
metrics: a re-score rewrites both and records the version and time. A cell
whose ``reference_version`` lags the sample's is shown without metrics until
it is re-scored, so no view ever pairs metrics with a reference other than the
one it displays.
"""

from __future__ import annotations

import hashlib
import uuid

from django.conf import settings
from django.db import models


class SampleCategory(models.TextChoices):
    # Spec p.13 dataset mix: 4 plain, 3 long, 3 fast, 3 RU/EN, 3 names/terms,
    # 2 noisy, 2 numbers/dates.
    PLAIN = "plain", "plain"
    LONG = "long", "long"
    FAST = "fast", "fast"
    MIXED = "mixed", "ru/en"
    NAMES = "names", "names/terms"
    NOISY = "noisy", "noisy"
    NUMBERS = "numbers", "numbers/dates"


class BenchSample(models.Model):
    # Primary key.
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=200, help_text="Display name; the submission time when left empty.")
    reference = models.TextField(
        blank=True,
        default="",
        help_text="Reference transcript: punctuation, case and entities as spoken. Empty = not yet given.",
    )
    reference_version = models.PositiveIntegerField(default=1, help_text="Bumped on every reference edit.")
    reference_updated_at = models.DateTimeField(
        null=True, blank=True, help_text="When the reference last changed."
    )
    category = models.CharField(
        max_length=16,
        choices=SampleCategory.choices,
        default=SampleCategory.PLAIN,
        help_text="Dataset mix bucket (spec p.13).",
    )
    language = models.CharField(max_length=8, default="ru", help_text="ru | en | mixed")
    entities = models.JSONField(
        default=list, blank=True, help_text="Entity strings the hypothesis must contain verbatim."
    )
    audio = models.BinaryField(help_text="The stored audio: WAV PCM 16 kHz mono.")
    audio_filename = models.CharField(max_length=255, help_text="Filename of the stored WAV.")
    audio_content_type = models.CharField(
        max_length=100, default="audio/wav", help_text="Content type of the stored audio."
    )
    audio_sha256 = models.CharField(
        max_length=64, editable=False, help_text="sha256 of the stored audio bytes."
    )
    audio_bytes = models.PositiveIntegerField(editable=False, help_text="Size of the stored audio.")
    audio_duration = models.FloatField(
        null=True, blank=True, help_text="Seconds of audio, from the stored WAV."
    )
    source_filename = models.CharField(
        max_length=255, blank=True, default="", help_text="Filename as uploaded or recorded."
    )
    source_content_type = models.CharField(
        max_length=100, blank=True, default="", help_text="Content type as uploaded or recorded."
    )
    source_bytes = models.PositiveIntegerField(
        null=True, blank=True, help_text="Size as uploaded or recorded."
    )
    # Who added the sample.
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    # When the sample was added.
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def save(self, *args, **kwargs):
        data = bytes(self.audio)
        self.audio_sha256 = hashlib.sha256(data).hexdigest()
        self.audio_bytes = len(data)
        super().save(*args, **kwargs)

    @property
    def has_reference(self) -> bool:
        return bool(self.reference.strip())

    def __str__(self) -> str:
        return self.title


class BenchConfig(models.Model):
    """One column of the matrix: an engine model and its decode options."""

    # Primary key.
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True, help_text="Column title in the matrix.")
    model = models.CharField(max_length=100, help_text="Engine model id (ik-asr-engine/models.yaml).")
    # language / beam_size / decoding / prompt / hotwords — exactly the engine's form fields.
    params = models.JSONField(default=dict, blank=True)
    active = models.BooleanField(default=True, help_text="Included in new runs (when the engine serves it).")
    position = models.PositiveSmallIntegerField(default=0, help_text="Column order.")
    # When the configuration was added.
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["position", "name"]

    def __str__(self) -> str:
        return self.name


class RunStatus(models.TextChoices):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class BenchRun(models.Model):
    # Primary key.
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=200, blank=True, help_text="Optional label.")
    # The configurations as they were at creation: editing a config later must
    # not rewrite what an old run measured.
    configs = models.JSONField(default=list)
    # Configurations left out at creation because the engine could not serve
    # them: [{id, name, model, reason, detail}].
    skipped = models.JSONField(default=list, blank=True)
    status = models.CharField(
        max_length=16, choices=RunStatus.choices, default=RunStatus.QUEUED, help_text="Run state."
    )
    # Who started the run.
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    # When the run was created.
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True, help_text="When the last cell finished.")

    class Meta:
        ordering = ["-created_at"]


class ResultStatus(models.TextChoices):
    PENDING = "pending"
    DONE = "done"
    FAILED = "failed"


class BenchResult(models.Model):
    """One cell: a sample transcribed under one configuration of one run."""

    # The run this cell belongs to.
    run = models.ForeignKey(BenchRun, on_delete=models.CASCADE, related_name="results")
    # The row of the matrix.
    sample = models.ForeignKey(BenchSample, on_delete=models.CASCADE, related_name="results")
    config_id = models.UUIDField(help_text="The column: a configuration id from the run snapshot.")
    status = models.CharField(
        max_length=16, choices=ResultStatus.choices, default=ResultStatus.PENDING, help_text="Cell state."
    )
    attempts = models.PositiveSmallIntegerField(default=0, help_text="Transcription attempts so far.")
    # The reference the metrics below were computed against (empty = none
    # given, no metrics), and its version on the sample; a re-score after a
    # reference edit rewrites all three together with the metrics.
    reference = models.TextField(blank=True, default="")
    reference_version = models.PositiveIntegerField(default=0)
    scored_at = models.DateTimeField(null=True, blank=True, help_text="When the metrics were last computed.")
    audio_sha256 = models.CharField(max_length=64, help_text="sha256 of the audio that was transcribed.")
    hypothesis = models.TextField(blank=True, help_text="Engine output, kept across re-scores.")
    metrics = models.JSONField(
        default=dict, blank=True, help_text="Engine /v1/score output; empty without a reference."
    )
    infer_ms = models.FloatField(null=True, blank=True, help_text="Inference time, ms (server, not phone).")
    duration = models.FloatField(null=True, blank=True, help_text="Audio seconds as the engine measured.")
    rtf = models.FloatField(null=True, blank=True, help_text="Real-time factor (server, not phone).")
    runtime = models.JSONField(default=dict, blank=True, help_text="Engine runtime versions.")
    error = models.TextField(blank=True, help_text="Last failure, if any.")
    finished_at = models.DateTimeField(null=True, blank=True, help_text="When the cell was last processed.")

    class Meta:
        ordering = ["run", "sample__created_at", "config_id"]
        constraints = [
            models.UniqueConstraint(fields=["run", "sample", "config_id"], name="bench_result_cell_unique"),
        ]
        indexes = [models.Index(fields=["status", "run"])]
