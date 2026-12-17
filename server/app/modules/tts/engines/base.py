from abc import ABC, abstractmethod
from dataclasses import dataclass
from threading import Lock

import numpy as np


class UnknownModelError(KeyError):
    """Requested TTS model name is not registered."""


@dataclass(frozen=True)
class VoiceInfo:
    id: int
    name: str


class TTSEngine(ABC):
    """Common interface every local TTS model implements."""

    name: str
    sample_rate: int
    voices: list[VoiceInfo]

    def __init__(self) -> None:
        self.lock = Lock()
        self.voices = []

    @abstractmethod
    def load(self) -> None:
        """Download (if needed) and load the model into memory."""

    @abstractmethod
    def synthesize(
        self, text: str, voice_id: int, speed: float = 1.0
    ) -> np.ndarray:
        """Return mono float32 audio at `sample_rate`."""

    def resolve_voice(self, voice: str | int) -> int:
        """Accept a voice id (int or numeric str) or a voice name."""
        by_id = {v.id for v in self.voices}
        by_name = {v.name.lower(): v.id for v in self.voices}

        if isinstance(voice, str) and voice.strip().lower() in by_name:
            return by_name[voice.strip().lower()]
        try:
            vid = int(voice)
        except (TypeError, ValueError):
            vid = None
        if vid in by_id:
            return vid
        raise ValueError(
            f"Unknown voice {voice!r} for model {self.name!r}. "
            f"Available: {[f'{v.id}:{v.name}' for v in self.voices]}"
        )
