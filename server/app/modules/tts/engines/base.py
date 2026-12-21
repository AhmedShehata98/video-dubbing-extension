from abc import ABC, abstractmethod
from dataclasses import dataclass
from os import getenv
from pathlib import Path
from threading import Lock

import numpy as np

PEAK = 0.95


class UnknownModelError(KeyError):
    """Requested TTS model name is not registered."""


class ModelNotReadyError(RuntimeError):
    """The model's weights have not been downloaded yet."""


class ModelUnavailableError(RuntimeError):
    """This machine cannot run the model (missing packages or hardware)."""


@dataclass(frozen=True)
class VoiceInfo:
    id: int
    name: str


@dataclass(frozen=True)
class ModelSource:
    """Files of one Hugging Face repo, saved under `models_dir() / folder`."""

    repo_id: str
    patterns: tuple[str, ...]
    folder: str


def models_dir() -> Path:
    default = Path(__file__).resolve().parents[4] / "models"
    return Path(getenv("TTS_MODELS_DIR") or default)


def normalize_peak(wave: np.ndarray) -> np.ndarray:
    peak = float(np.max(np.abs(wave))) if wave.size else 0.0
    return wave * (PEAK / peak) if peak > 0 else wave


class TTSEngine(ABC):
    """Common interface every TTS model implements."""

    name: str
    sample_rate: int
    voices: list[VoiceInfo]

    # Shown to the user before the model is downloaded.
    label: str = ""
    size_bytes: int | None = None
    license: str | None = None
    note: str | None = None

    sources: tuple[ModelSource, ...] = ()
    # Relative to `models_dir()`; all present means the model is downloaded.
    required_files: tuple[str, ...] = ()
    # Small models are fetched by the request that needs them.
    auto_download: bool = False
    device: str | None = None

    def __init__(self) -> None:
        self.lock = Lock()
        self.voices = []

    def unavailable_reason(self) -> str | None:
        return None

    def is_downloaded(self) -> bool:
        root = models_dir()
        return all((root / name).is_file() for name in self.required_files)

    def download(self) -> None:
        from huggingface_hub import snapshot_download

        for source in self.sources:
            snapshot_download(
                repo_id=source.repo_id,
                local_dir=models_dir() / source.folder,
                allow_patterns=list(source.patterns),
            )

    @abstractmethod
    def load(self) -> None:
        """Load the downloaded model into memory."""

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
