"""Import benchmark samples from an ik-bench manifest (one JSON object a line:
id, audio, reference, language, category, entities). Audio is converted to WAV
16 kHz mono like any other sample; a sample whose converted audio hash is
already present is skipped, so re-running an import is safe."""

import json
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand, CommandError

from apps.ik_stand import audio as audio_mod
from apps.ik_stand import samples
from apps.ik_stand.models import BenchSample, SampleCategory

_CATEGORIES = {c.value for c in SampleCategory}
_LANGUAGES = {"ru", "en", "mixed"}


class Command(BaseCommand):
    help = "Import benchmark samples from an ik-bench manifest.jsonl."

    def add_arguments(self, parser):
        parser.add_argument("manifest", type=Path)

    def handle(self, *args, manifest: Path, **kwargs):
        if not manifest.is_file():
            raise CommandError(f"{manifest}: no such file")
        known = set(BenchSample.objects.values_list("audio_sha256", flat=True))
        added = skipped = 0
        for line in manifest.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            path = manifest.parent / item["audio"]
            raw = path.read_bytes()
            try:
                wav = audio_mod.to_wav16k_mono(raw, suffix=path.suffix.lower())
            except audio_mod.AudioConversionError as exc:
                raise CommandError(f"{path}: {exc}") from exc
            if audio_mod.sha256(wav.data) in known:
                skipped += 1
                continue
            category = str(item.get("category") or "")
            language = str(item.get("language") or "ru")
            sample = samples.create_sample(
                audio_file=SimpleUploadedFile(
                    path.name,
                    raw,
                    content_type="audio/wav" if path.suffix.lower() == ".wav" else "application/octet-stream",
                ),
                title=str(item.get("id") or path.stem)[:200],
                reference=str(item.get("reference") or ""),
                category=category if category in _CATEGORIES else SampleCategory.PLAIN,
                language=language if language in _LANGUAGES else "ru",
                entities=[str(e) for e in item.get("entities") or []],
            )
            known.add(sample.audio_sha256)
            added += 1
        self.stdout.write(f"ik_bench_import: {added} added, {skipped} already present")
