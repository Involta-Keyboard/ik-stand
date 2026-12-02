from django.contrib import admin

from .models import BenchConfig, BenchResult, BenchRun, BenchSample


@admin.register(BenchSample)
class BenchSampleAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "language", "audio_bytes", "reference_version", "created_at")
    exclude = ("audio",)
    readonly_fields = (
        "audio_sha256",
        "audio_bytes",
        "audio_filename",
        "audio_content_type",
        "audio_duration",
        "source_filename",
        "source_content_type",
        "source_bytes",
        "reference_version",
        "reference_updated_at",
    )


@admin.register(BenchConfig)
class BenchConfigAdmin(admin.ModelAdmin):
    list_display = ("name", "model", "active", "position")
    list_editable = ("active", "position")


@admin.register(BenchRun)
class BenchRunAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "status", "created_at", "finished_at")


@admin.register(BenchResult)
class BenchResultAdmin(admin.ModelAdmin):
    list_display = ("run", "sample", "config_id", "status", "attempts")
    list_filter = ("status",)
