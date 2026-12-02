"""Benchmark samples: create from any audio, edit, auto title."""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from . import audio as audio_mod
from . import bench
from .models import BenchSample

TITLE_FORMAT = "%Y-%m-%d %H:%M:%S"


def auto_title(now=None) -> str:
    """The submission date and time in the stand's TIME_ZONE."""
    return timezone.localtime(now or timezone.now()).strftime(TITLE_FORMAT)


def create_sample(*, audio_file, title: str = "", reference: str = "", user=None, **fields) -> BenchSample:
    """Store *audio_file* as WAV 16 kHz mono with its original name and type
    kept as metadata. Raises ``audio.AudioConversionError``."""
    raw = audio_file.read()
    name = getattr(audio_file, "name", "") or "audio"
    suffix = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    wav = audio_mod.to_wav16k_mono(raw, suffix=suffix)
    reference = (reference or "").strip()
    sample = BenchSample(
        title=((title or "").strip() or auto_title())[:200],
        reference=reference,
        reference_updated_at=timezone.now() if reference else None,
        audio=wav.data,
        audio_filename=audio_mod.wav_filename(name)[:255],
        audio_content_type=audio_mod.CONTENT_TYPE,
        audio_duration=wav.duration,
        source_filename=name[:255],
        source_content_type=(getattr(audio_file, "content_type", None) or "application/octet-stream")[:100],
        source_bytes=len(raw),
        created_by=user,
        **fields,
    )
    sample.save()
    return sample


def update_sample(sample: BenchSample, data: dict) -> tuple[int, int]:
    """Apply *data*; a changed reference gets a new version and its cells are
    re-scored (hypotheses kept). Returns (re-scored, left for the worker)."""
    changed_ref = False
    entities_changed = "entities" in data and list(data["entities"]) != list(sample.entities or [])
    with transaction.atomic():
        for key in ("category", "language", "entities"):
            if key in data:
                setattr(sample, key, data[key])
        if "title" in data:
            sample.title = data["title"].strip() or sample.title
        if "reference" in data and data["reference"].strip() != sample.reference:
            sample.reference = data["reference"].strip()
            changed_ref = True
        if changed_ref or entities_changed:
            # Entity accuracy is part of the score: a new entity list also
            # needs the cells scored again.
            sample.reference_version += 1
            sample.reference_updated_at = timezone.now()
        sample.save()
    if changed_ref or entities_changed:
        return bench.rescore_sample(sample)
    return 0, 0
