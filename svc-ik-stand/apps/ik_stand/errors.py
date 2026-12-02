"""Error keys of the speech benchmark API (``error.<status>.<slug>``)."""

from stapel_core.django.api.errors import register_service_errors

ERR_400_AUDIO_REQUIRED = "error.400.bench_audio_required"
ERR_400_AUDIO_UNDECODABLE = "error.400.bench_audio_undecodable"
ERR_413_AUDIO_TOO_LARGE = "error.413.bench_audio_too_large"
ERR_400_ENTITIES_INVALID = "error.400.bench_entities_invalid"
ERR_400_PARAMS_INVALID = "error.400.bench_params_invalid"
ERR_400_RUN_EMPTY = "error.400.bench_run_empty"
ERR_400_NOTHING_AVAILABLE = "error.400.bench_nothing_available"
ERR_404_SAMPLE_NOT_FOUND = "error.404.bench_sample_not_found"
ERR_404_CONFIG_NOT_FOUND = "error.404.bench_config_not_found"
ERR_404_RUN_NOT_FOUND = "error.404.bench_run_not_found"
ERR_502_ENGINE_UNREACHABLE = "error.502.bench_engine_unreachable"

register_service_errors(
    {
        ERR_400_AUDIO_REQUIRED: "Attach or record the audio.",
        ERR_400_AUDIO_UNDECODABLE: "The audio could not be decoded: {detail}",
        ERR_413_AUDIO_TOO_LARGE: "The audio is larger than {limit} bytes.",
        ERR_400_ENTITIES_INVALID: "Entities must be a list of strings.",
        ERR_400_PARAMS_INVALID: "Unknown parameters {unknown}; allowed: {allowed}.",
        ERR_400_RUN_EMPTY: "A run needs at least one sample and one configuration.",
        ERR_400_NOTHING_AVAILABLE: "The engine serves none of the chosen configurations.",
        ERR_404_SAMPLE_NOT_FOUND: "No such sample.",
        ERR_404_CONFIG_NOT_FOUND: "No such configuration.",
        ERR_404_RUN_NOT_FOUND: "No such run.",
        ERR_502_ENGINE_UNREACHABLE: "The ASR engine is unreachable: {detail}",
    },
    language="en",
)
