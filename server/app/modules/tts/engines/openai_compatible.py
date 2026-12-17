from io import BytesIO

import numpy as np
import requests
import soundfile as sf

from .base import TTSEngine, VoiceInfo

TIMEOUT_SECONDS = (5, 120)  # connect, read


class LocalTTSError(RuntimeError):
    """The local TTS server could not be reached or returned an error."""


def speech_url(base_url: str) -> str:
    base = base_url.rstrip("/")
    if not base.endswith("/v1"):
        base += "/v1"
    return f"{base}/audio/speech"


class OpenAICompatibleEngine(TTSEngine):
    """A TTS model served on this machine behind the OpenAI speech API
    (Kokoro-FastAPI, LocalAI, openedai-speech, ...).

    The voice is fixed per engine: it is any string the server accepts,
    so it is registered as the only voice for `resolve_voice`.
    """

    def __init__(self, base_url: str, model: str, voice: str):
        super().__init__()
        self.name = f"local:{model}"
        self.url = speech_url(base_url)
        self.model = model
        self.voice = voice
        self.voices = [VoiceInfo(0, voice)]
        # Replaced by the rate of the first response.
        self.sample_rate = 24000

    def load(self) -> None:
        """Nothing to load: the model runs in another process."""

    def synthesize(self, text: str, voice_id: int, speed: float = 1.0) -> np.ndarray:
        body = {
            "model": self.model,
            "input": text,
            "voice": self.voice,
            "response_format": "wav",
            "speed": speed,
        }
        try:
            response = requests.post(self.url, json=body, timeout=TIMEOUT_SECONDS)
        except requests.RequestException as exc:
            raise LocalTTSError(
                f"Could not reach the local TTS server at {self.url}: {exc}"
            ) from exc
        if not response.ok:
            raise LocalTTSError(
                f"Local TTS server returned {response.status_code}: "
                f"{response.text[:300]}"
            )

        try:
            wave, rate = sf.read(BytesIO(response.content), dtype="float32")
        except Exception as exc:
            raise LocalTTSError(
                f"Local TTS server did not return WAV audio: {exc}"
            ) from exc
        if wave.ndim > 1:
            wave = wave.mean(axis=1)
        self.sample_rate = int(rate)
        return wave
