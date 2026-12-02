"""Bounded offline Kokoro synthesis; no downloads, provider fallback or saved audio."""

from dataclasses import asdict, dataclass
import io
import os
from pathlib import Path
import wave

os.environ["OPENBLAS_NUM_THREADS"] = "2"
os.environ["OMP_NUM_THREADS"] = "2"
from scripts.fetch_cpu_model import ROOT
from .local_voices import is_local_voice, local_voice_catalog, validate_voice_settings, voice_pack_status


MAX_TEXT = 280
MAX_SECONDS = 25
SAMPLE_RATE = 16000
LEAD_SAMPLES = 2880
TAIL_SAMPLES = 6400
# Qualification tools use PowerShell for process inspection, never for speech.
POWERSHELL = Path(os.environ.get("SystemRoot", r"C:\Windows")) / (
    r"System32\WindowsPowerShell\v1.0\powershell.exe"
)


@dataclass(frozen=True)
class VoiceSettings:
    pitch: int = 0
    rate: int = 0
    emphasis: str = "none"
    bass: int = 0
    treble: int = 0

    @classmethod
    def parse(cls, values: object) -> "VoiceSettings":
        if not isinstance(values, dict) or set(values) - set(asdict(cls())):
            raise ValueError("Supply only pitch, rate, emphasis, bass and treble voice settings.")
        settings = cls(**values)
        for name, low, high in (("pitch", -8, 8), ("rate", -5, 5),
                                ("bass", -6, 6), ("treble", -6, 6)):
            value = getattr(settings, name)
            if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
                raise ValueError(f"Voice {name} must be an integer from {low} to {high}.")
        if settings.emphasis not in ("none", "reduced", "moderate", "strong"):
            raise ValueError("Choose none, reduced, moderate or strong emphasis.")
        return settings


def preferred_voice(voices: list[dict[str, str]]) -> str:
    for voice in voices:
        if is_local_voice(voice["name"]):
            return voice["name"]
    raise RuntimeError("No Kokoro voice is installed. Microsoft speech is archived; no fallback.")


def shape_tone(raw: bytes, bass: int, treble: int) -> bytes:
    if bass == treble == 0:
        return raw
    import numpy as np

    samples = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768
    # Separate the clip's ends before applying the FFT-domain shelves.
    padding = SAMPLE_RATE // 2
    padded = np.pad(samples, (padding, padding))
    frequencies = np.fft.rfftfreq(len(padded), 1 / SAMPLE_RATE)
    low = 1 / (1 + (frequencies / 300) ** 4)
    high = 1 - 1 / (1 + (frequencies / 2200) ** 4)
    gain = 10 ** ((bass * low + treble * high) / 20)
    shaped = np.fft.irfft(np.fft.rfft(padded) * gain, n=len(padded))[padding:padding + len(samples)]
    peak = float(np.max(np.abs(shaped)))
    if peak > 0.98:
        shaped *= 0.98 / peak
    return np.rint(shaped * 32767).astype("<i2").tobytes()


@dataclass(frozen=True)
class Speech:
    wav: bytes
    pcm: bytes
    voice: str
    settings: VoiceSettings = VoiceSettings()

    @property
    def seconds(self) -> float:
        return len(self.pcm) / (2 * SAMPLE_RATE)


def validate_text(text: object) -> str:
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
        raise ValueError(f"Enter 1-{MAX_TEXT} characters of plain text.")
    if any(ord(c) < 32 and c not in "\n\t\r" for c in text):
        raise ValueError("Text contains unsupported control characters.")
    if any(0xD800 <= ord(c) <= 0xDFFF for c in text):
        raise ValueError("Text contains an invalid Unicode surrogate.")
    if "\ufffe" in text or "\uffff" in text:
        raise ValueError("Text contains an unsupported XML character.")
    return text.strip()


def installed_voices() -> list[dict[str, str]]:
    voices = local_voice_catalog()
    if not voices:
        raise RuntimeError(voice_pack_status()["message"] + " Microsoft speech is archived; no fallback.")
    return voices


def package_pcm(raw: bytes) -> bytes:
    with io.BytesIO() as output:
        with wave.open(output, "wb") as stream:
            stream.setnchannels(1)
            stream.setsampwidth(2)
            stream.setframerate(SAMPLE_RATE)
            stream.writeframes(raw)
        return output.getvalue()


def synthesize(
    text: object, voice: str, voices: list[dict[str, str]],
    settings: VoiceSettings = VoiceSettings(),
) -> Speech:
    text = validate_text(text)
    settings = VoiceSettings.parse(asdict(settings))
    if voice not in [v["name"] for v in voices]:
        raise ValueError("Choose one of the installed Kokoro English voices.")
    validate_voice_settings(voice, settings)
    from .agent_speech import SpeechWorker
    worker = SpeechWorker()
    try:
        return worker.synthesize(text, voice, voices, settings)
    finally:
        worker.close()


def finish_speech(raw: bytes, voice: str, settings: VoiceSettings) -> Speech:
    if not raw or len(raw) % 2:
        raise RuntimeError("Local speech produced empty or truncated PCM.")
    if len(raw) > MAX_SECONDS * SAMPLE_RATE * 2:
        raise ValueError(f"Speech must fit within {MAX_SECONDS} seconds; shorten the text.")
    raw = shape_tone(raw, settings.bass, settings.treble)
    pcm = bytes(LEAD_SAMPLES * 2) + raw + bytes(TAIL_SAMPLES * 2)
    if len(pcm) > MAX_SECONDS * SAMPLE_RATE * 2:
        raise ValueError(f"Speech must fit within {MAX_SECONDS} seconds; shorten the text.")
    return Speech(package_pcm(pcm), pcm, voice, settings)
