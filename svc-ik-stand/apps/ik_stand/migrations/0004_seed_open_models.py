"""Matrix columns for the main open-licence models (owner, 2026-12-01).

A configuration is created only when no configuration already runs the same
engine model with the same params, so a column the owner renamed or switched
off stays as it is (only the columns 0002 seeded, under their seeded names,
are moved into the family order). Whether a column runs is decided per run by what the
engine serves (``bench.engine_status``), not here: a seeded model the engine
does not serve yet is skipped with a visible reason.
"""

from django.db import migrations

BEAM_HOTWORDS = {"decoding": "modified_beam_search", "hotwords": ""}

# (name, engine model id, params, active)
SEED = [
    ("GigaAM v3 RNNT", "gigaam-v3-e2e-rnnt", {}, True),
    ("GigaAM v3 CTC", "gigaam-v3-e2e-ctc", {}, False),
    ("GigaAM v3 RNNT (no punctuation)", "gigaam-v3-rnnt", {}, True),
    ("GigaAM v3 RNNT sherpa", "gigaam-v3-e2e-rnnt-sherpa", {}, True),
    ("GigaAM v4 RNNT", "gigaam-v4-e2e-rnnt", {}, True),
    ("GigaAM v4 RNNT beam+hotwords", "gigaam-v4-e2e-rnnt", BEAM_HOTWORDS, True),
    ("Parakeet TDT v3", "parakeet-tdt-0.6b-v3", {}, True),
    ("Parakeet TDT v3 sherpa", "parakeet-tdt-0.6b-v3-sherpa", {}, True),
    ("Whisper small", "whisper-small", {}, True),
    ("Whisper turbo", "whisper-large-v3-turbo", {}, False),
    ("FUTO Whisper base", "futo-whisper-base-acft", {}, True),
    ("FUTO Whisper small", "futo-whisper-small-acft", {}, True),
    ("T-one", "t-one", {}, True),
]


def seed(apps, schema_editor):
    BenchConfig = apps.get_model("ik_stand_local", "BenchConfig")
    existing = list(BenchConfig.objects.all())
    for position, (name, model, params, active) in enumerate(SEED):
        same = [c for c in existing if c.model == model and (c.params or {}) == params]
        if same:
            # The columns 0002 seeded take their place in the family order.
            for c in same:
                if c.name == name:
                    c.position = position
                    c.save(update_fields=["position"])
            continue
        if BenchConfig.objects.filter(name=name).exists():
            name = f"{name} ({model})"
        existing.append(
            BenchConfig.objects.create(
                name=name,
                model=model,
                params=dict(params),
                active=active,
                position=position,
            )
        )


class Migration(migrations.Migration):
    dependencies = [("ik_stand_local", "0003_matrix_reference_optional")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
