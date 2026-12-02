"""Engine models as stapel-agent STT providers.

The engine speaks the OpenAI ``verbose_json`` dialect, so every model is the
built-in ``whisper-http`` adapter with a per-registration ``speech_model`` pin
(``WHISPER_BASE_URL`` points at the engine). No new adapter code: recordings'
``transcribe`` stage reaches any engine model by provider name.

Keep the ids in sync with ``models.yaml`` in ik-asr-engine.
"""

from stapel_agent.stt.providers.whisper_http import WhisperHttpProvider


class _Engine(WhisperHttpProvider):
    supports_diarization = False


class GigaAmV3E2eRnnt(_Engine):
    name = "ik-gigaam-v3-e2e-rnnt"
    speech_model = "gigaam-v3-e2e-rnnt"
    supported_languages = frozenset({"ru"})


class GigaAmV3E2eCtc(_Engine):
    name = "ik-gigaam-v3-e2e-ctc"
    speech_model = "gigaam-v3-e2e-ctc"
    supported_languages = frozenset({"ru"})


class ParakeetTdtV3(_Engine):
    name = "ik-parakeet-tdt-0.6b-v3"
    speech_model = "parakeet-tdt-0.6b-v3"
    supported_languages = frozenset({"ru", "en"})


class WhisperSmall(_Engine):
    name = "ik-whisper-small"
    speech_model = "whisper-small"


class WhisperTurbo(_Engine):
    name = "ik-whisper-large-v3-turbo"
    speech_model = "whisper-large-v3-turbo"


PROVIDERS = {
    cls.name: f"{__name__}.{cls.__name__}"
    for cls in (GigaAmV3E2eRnnt, GigaAmV3E2eCtc, ParakeetTdtV3, WhisperSmall, WhisperTurbo)
}
