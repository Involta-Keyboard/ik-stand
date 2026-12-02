"""Request validation (DRF) and response serializers (over dto.py) of the
speech benchmark API."""

import json

from django.conf import settings
from rest_framework import serializers
from stapel_core.django.api.errors import StapelValidationError
from stapel_core.django.api.serializers import StapelDataclassSerializer

from . import bench
from .dto import ConfigDTO, EngineModelDTO, MatrixDTO, RunDTO, SampleDTO
from .errors import (
    ERR_400_AUDIO_REQUIRED,
    ERR_400_ENTITIES_INVALID,
    ERR_400_PARAMS_INVALID,
    ERR_413_AUDIO_TOO_LARGE,
)
from .models import BenchConfig, SampleCategory


class StringListField(serializers.Field):
    """A list of strings; a multipart form sends it as a JSON string."""

    def to_internal_value(self, data):
        if isinstance(data, str):
            try:
                data = json.loads(data) if data.strip() else []
            except ValueError:
                raise StapelValidationError(ERR_400_ENTITIES_INVALID) from None
        if not isinstance(data, list) or not all(isinstance(v, str) for v in data):
            raise StapelValidationError(ERR_400_ENTITIES_INVALID)
        return [v.strip() for v in data if v.strip()]

    def to_representation(self, value):
        return list(value or [])


class SampleUpdateSerializer(serializers.Serializer):
    """Editable fields of a sample. A reference edit re-scores its cells."""

    title = serializers.CharField(max_length=200, required=False, allow_blank=True)
    reference = serializers.CharField(required=False, allow_blank=True, trim_whitespace=True)
    category = serializers.ChoiceField(choices=SampleCategory.choices, required=False)
    language = serializers.ChoiceField(choices=["ru", "en", "mixed"], required=False)
    entities = StringListField(required=False)


class SampleCreateSerializer(SampleUpdateSerializer):
    """A new sample: an uploaded file or a browser dictation, any format
    ffmpeg decodes. Title and reference may be empty."""

    audio_file = serializers.FileField()
    transcribe = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        f = attrs.get("audio_file")
        if f is None:
            raise StapelValidationError(ERR_400_AUDIO_REQUIRED)
        limit = settings.IK_BENCH["MAX_AUDIO_BYTES"]
        if f.size > limit:
            raise StapelValidationError(ERR_413_AUDIO_TOO_LARGE, params={"limit": limit})
        return attrs

    def to_internal_value(self, data):
        if not data.get("audio_file"):
            raise StapelValidationError(ERR_400_AUDIO_REQUIRED)
        return super().to_internal_value(data)


class ConfigWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = BenchConfig
        fields = ["name", "model", "params", "active", "position"]

    def validate_params(self, value):
        unknown = (
            sorted(set(value) - set(bench.PARAM_KEYS)) if isinstance(value, dict) else ["<not an object>"]
        )
        if unknown:
            raise StapelValidationError(
                ERR_400_PARAMS_INVALID,
                params={"unknown": ", ".join(unknown), "allowed": ", ".join(bench.PARAM_KEYS)},
            )
        return value


class CreateRunSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, required=False, allow_blank=True)
    config_ids = serializers.ListField(child=serializers.UUIDField(), required=False)
    sample_ids = serializers.ListField(child=serializers.UUIDField(), required=False)


class SampleSerializer(StapelDataclassSerializer):
    class Meta:
        dataclass = SampleDTO


class ConfigSerializer(StapelDataclassSerializer):
    class Meta:
        dataclass = ConfigDTO


class RunSerializer(StapelDataclassSerializer):
    class Meta:
        dataclass = RunDTO


class MatrixSerializer(StapelDataclassSerializer):
    class Meta:
        dataclass = MatrixDTO


class EngineModelSerializer(StapelDataclassSerializer):
    class Meta:
        dataclass = EngineModelDTO
