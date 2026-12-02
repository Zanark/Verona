"""One bounded RAM-only Kokoro worker; neural loading remains lazy in the child."""

from dataclasses import asdict
import base64
import json
import os
from pathlib import Path
import queue
import subprocess
import threading
import sys

from .speech import Speech, VoiceSettings, finish_speech, installed_voices, validate_text
from .local_voices import validate_voice_settings


class SpeechWorker:
    def __init__(self) -> None:
        installed_voices()
        self.label = "Local Kokoro"
        environment = {k: os.environ[k] for k in (
            "SystemRoot", "SystemDrive", "ProgramData", "ALLUSERSPROFILE", "WINDIR",
            "TEMP", "TMP", "USERPROFILE", "APPDATA", "LOCALAPPDATA")
            if k in os.environ}
        environment.update(OPENBLAS_NUM_THREADS="2", OMP_NUM_THREADS="2")
        self.process = subprocess.Popen(
            [sys.executable, "-m", "verona.local_voice_worker"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", env=environment,
            cwd=Path(__file__).resolve().parents[1],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.results = queue.Queue(maxsize=1)
        self.error = None
        self.lock = threading.Lock()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        try:
            self.voices = self._call({"action": "voices"})["voices"]
            if (not isinstance(self.voices, list) or not self.voices
                    or any(not isinstance(v, dict) or not isinstance(v.get("culture"), str)
                           for v in self.voices)):
                raise RuntimeError("No valid English Kokoro voice is installed.")
            for voice in self.voices:
                validate_voice_settings(voice.get("name"), VoiceSettings())
        except (OSError, RuntimeError, ValueError, KeyError):
            self.close()
            raise

    def _read(self) -> None:
        try:
            while True:
                line = self.process.stdout.readline(1_100_001)
                if not line:
                    raise RuntimeError(f"{self.label} worker exited; restart the named agent host.")
                if len(line) > 1_100_000:
                    raise RuntimeError(f"{self.label} worker returned oversized audio.")
                result = json.loads(line.lstrip("\ufeff"))
                if not isinstance(result, dict):
                    raise RuntimeError(f"{self.label} worker returned an invalid response.")
                self.results.put_nowait(result)
        except (OSError, ValueError, RuntimeError, queue.Full) as error:
            self.error = str(error) or f"Unexpected extra {self.label} response."
            try:
                self.results.put_nowait({"error": self.error})
            except queue.Full:
                pass  # The consumer also checks self.error before accepting its response.

    def _call(self, request: dict) -> dict:
        if not self.lock.acquire(blocking=False):
            raise RuntimeError(f"{self.label} worker is already busy; no request was queued.")
        try:
            if self.error:
                raise RuntimeError(self.error)
            self.process.stdin.write(json.dumps(request, ensure_ascii=True) + "\n")
            self.process.stdin.flush()
            try:
                result = self.results.get(timeout=45)
            except queue.Empty as error:
                self.close()
                raise RuntimeError(f"{self.label} exceeded 45 seconds; no speech was retried.") from error
            if self.error or "error" in result:
                raise RuntimeError(self.error or result["error"])
            return result
        finally:
            self.lock.release()

    def synthesize(self, text: object, voice: str, voices: list[dict],
                   settings: VoiceSettings) -> Speech:
        text = validate_text(text)
        settings = VoiceSettings.parse(asdict(settings))
        if voice not in [v["name"] for v in self.voices]:
            raise ValueError("Choose one of the installed Kokoro English voices.")
        validate_voice_settings(voice, settings)
        response = self._call(
            {"action": "speak", "voice": voice, "text": text, "settings": asdict(settings)})
        if not isinstance(response.get("pcm"), str):
            raise RuntimeError(f"{self.label} worker omitted its PCM audio.")
        try:
            raw = base64.b64decode(response["pcm"], validate=True)
        except ValueError as error:
            raise RuntimeError(f"{self.label} worker returned invalid PCM encoding.") from error
        return finish_speech(raw, voice, settings)

    def close(self) -> None:
        self.process.stdin.close()
        if self.process.poll() is None:
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                self.process.wait(timeout=5)
        self.reader.join(timeout=5)
        if self.reader.is_alive():
            raise RuntimeError(f"Owned {self.label} reader did not stop.")
        self.process.stdout.close()
