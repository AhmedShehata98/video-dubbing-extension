from os import getenv
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, field_validator, model_validator

LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


def default_model() -> str:
    return getenv("TTS_DEFAULT_MODEL", "tiny-voca-arabic-v2.1")


class TTSSegment(BaseModel):
    """Same shape as /translate output: give `duration` or `end`."""

    id: int | None = Field(default=None, ge=0, description="Defaults to the segment's index")
    text: str = Field(min_length=1, max_length=1000)
    start: float = Field(ge=0)
    end: float | None = Field(default=None, gt=0)
    duration: float | None = Field(default=None, gt=0)
    speed: float = Field(default=1.0, ge=0.6, le=1.6)

    @model_validator(mode="after")
    def validate_timing(self):
        if self.end is None and self.duration is None:
            raise ValueError("Provide either 'end' or 'duration'")
        if self.end is None:
            self.end = round(self.start + self.duration, 3)
        if self.end <= self.start:
            raise ValueError("End must be greater than start")
        return self


class LocalTTSProvider(BaseModel):
    """A TTS server on this machine that speaks the OpenAI speech API."""

    base_url: str = Field(
        max_length=200, description="e.g. http://localhost:8880 (with or without /v1)"
    )
    model: str = Field(default="tts-1", min_length=1, max_length=100)

    @field_validator("base_url")
    @classmethod
    def check_loopback(cls, value: str) -> str:
        # The server has no authentication, so it must not fetch arbitrary URLs.
        parts = urlsplit(value.strip())
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise ValueError("base_url must be an http(s) URL")
        if parts.hostname.lower() not in LOOPBACK_HOSTS:
            raise ValueError(
                f"base_url must point at this machine ({sorted(LOOPBACK_HOSTS)})"
            )
        return value.strip().rstrip("/")


class TTSRequest(BaseModel):
    model: str = Field(default_factory=default_model)
    voice: str | int = Field(description="Voice name (e.g. 'am6') or id")
    segments: list[TTSSegment] = Field(min_length=1, max_length=200)
    provider: LocalTTSProvider | None = Field(
        default=None, description="Use a local TTS server instead of `model`"
    )


class SynthesizedSegment(BaseModel):
    id: int
    start: float
    end: float
    duration: float = Field(description="Actual audio length in seconds")
    audio_base64: str = Field(description="Base64 of a mono 16-bit WAV")


class TTSResult(BaseModel):
    model: str
    voice: str
    sample_rate: int
    format: str = "wav"
    segments: list[SynthesizedSegment]


class TTSError(BaseModel):
    code: str
    message: str


class TTSResponse(BaseModel):
    success: bool
    data: TTSResult | None = None
    error: TTSError | None = None


class VoiceOut(BaseModel):
    id: int
    name: str


class ModelInfo(BaseModel):
    name: str
    label: str
    status: str = Field(
        description="unavailable | not_downloaded | downloading | ready | loaded | error"
    )
    progress: float | None = Field(default=None, description="0 to 1 while downloading")
    size_bytes: int | None = None
    license: str | None = None
    note: str | None = None
    device: str | None = None
    error: str | None = None
    unavailable_reason: str | None = None
    loaded: bool
    sample_rate: int | None = None
    voices: list[VoiceOut] = Field(default_factory=list)
