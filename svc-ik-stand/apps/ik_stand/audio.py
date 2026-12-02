"""Benchmark audio normalisation: any input to WAV PCM s16le, 16 kHz, mono.

One canonical form for every sample, whatever produced it (an uploaded file,
a browser dictation in webm/opus or mp4/aac): the stored bytes are what every
model hears and what the reports cite by sha256. The conversion is
deterministic — the same input bytes give the same output bytes — because
ffmpeg runs with bit-exact flags and no metadata (no encoder tag, no dates).

ffmpeg reads and writes temporary files, not pipes: an mp4 with its index at
the end needs a seekable input, and a WAV written to a pipe cannot have its
header sizes patched after the fact.
"""

from __future__ import annotations

import hashlib
import os
import struct
import subprocess
import tempfile
from dataclasses import dataclass

SAMPLE_RATE = 16000
CHANNELS = 1
SAMPLE_WIDTH = 2
CONTENT_TYPE = "audio/wav"
FFMPEG_TIMEOUT_S = 300


class AudioConversionError(ValueError):
    """The input is not audio ffmpeg can decode (or decodes to nothing)."""


@dataclass(frozen=True)
class ConvertedAudio:
    """The canonical WAV and what was read off it."""

    data: bytes
    duration: float


def wav_info(data: bytes) -> tuple[int, int, int, int]:
    """(sample_rate, channels, bits_per_sample, data_bytes) of a RIFF/WAVE
    PCM file, read from its chunks."""
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise AudioConversionError("not a RIFF/WAVE file")
    pos, fmt, size = 12, None, None
    while pos + 8 <= len(data):
        cid, clen = data[pos : pos + 4], struct.unpack("<I", data[pos + 4 : pos + 8])[0]
        body = data[pos + 8 : pos + 8 + clen]
        if cid == b"fmt ":
            _tag, channels, rate, _br, _align, bits = struct.unpack("<HHIIHH", body[:16])
            fmt = (rate, channels, bits)
        elif cid == b"data":
            size = len(body)
            break
        pos += 8 + clen + (clen & 1)
    if fmt is None or size is None:
        raise AudioConversionError("WAVE file without fmt/data chunks")
    return (*fmt, size)


def to_wav16k_mono(data: bytes, *, suffix: str = "") -> ConvertedAudio:
    """Decode *data* with ffmpeg and return canonical WAV bytes."""
    if not data:
        raise AudioConversionError("empty file")
    with tempfile.TemporaryDirectory(prefix="ik-bench-audio-") as tmp:
        src = os.path.join(tmp, "in" + (suffix if suffix.startswith(".") and len(suffix) <= 8 else ""))
        dst = os.path.join(tmp, "out.wav")
        with open(src, "wb") as fh:
            fh.write(data)
        cmd = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-y",
            "-i",
            src,
            "-map",
            "0:a:0",
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
            "-fflags",
            "+bitexact",
            "-flags:a",
            "+bitexact",
            "-ac",
            str(CHANNELS),
            "-ar",
            str(SAMPLE_RATE),
            "-c:a",
            "pcm_s16le",
            "-f",
            "wav",
            dst,
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=FFMPEG_TIMEOUT_S, check=False)
        except FileNotFoundError as exc:  # the image installs ffmpeg; a bare venv may not
            raise AudioConversionError("ffmpeg is not installed") from exc
        except subprocess.TimeoutExpired as exc:
            raise AudioConversionError("ffmpeg timed out") from exc
        if proc.returncode != 0 or not os.path.exists(dst):
            tail = proc.stderr.decode("utf-8", "replace").strip().splitlines()[-1:] or ["no output"]
            raise AudioConversionError(f"ffmpeg could not decode the audio: {tail[0]}"[:500])
        with open(dst, "rb") as fh:
            out = fh.read()
    rate, channels, bits, size = wav_info(out)
    if size == 0:
        raise AudioConversionError("the audio decodes to no samples")
    return ConvertedAudio(data=out, duration=round(size / (rate * channels * bits // 8), 3))


def wav_filename(original: str) -> str:
    """The stored file's name: the original stem with a .wav extension."""
    base = os.path.basename(original or "").strip() or "audio"
    stem = base.rsplit(".", 1)[0] if "." in base else base
    return f"{(stem or 'audio')[:240]}.wav"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
