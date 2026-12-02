"""The ТЗ p.11 candidates as starting configurations (the p.13 mock compares
Parakeet, GigaAM and Whisper). GigaAM CTC and Whisper turbo are seeded off:
switch them on in the configuration list to widen the matrix."""

from django.db import migrations

SEED = [
    ("Parakeet TDT v3", "parakeet-tdt-0.6b-v3", True),
    ("GigaAM v3 RNNT", "gigaam-v3-e2e-rnnt", True),
    ("Whisper small", "whisper-small", True),
    ("GigaAM v3 CTC", "gigaam-v3-e2e-ctc", False),
    ("Whisper turbo", "whisper-large-v3-turbo", False),
]


def seed(apps, schema_editor):
    BenchConfig = apps.get_model("ik_stand_local", "BenchConfig")
    for position, (name, model, active) in enumerate(SEED):
        BenchConfig.objects.get_or_create(
            name=name, defaults={"model": model, "params": {}, "active": active, "position": position}
        )


class Migration(migrations.Migration):
    dependencies = [("ik_stand_local", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
