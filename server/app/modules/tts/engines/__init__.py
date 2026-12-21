import logging
from dataclasses import dataclass
from fnmatch import fnmatch
from threading import Lock, Thread
from typing import Callable

from .base import (
    ModelNotReadyError,
    ModelUnavailableError,
    TTSEngine,
    UnknownModelError,
    VoiceInfo,
    models_dir,
)
from .habibi import HabibiEngine
from .openai_compatible import LocalTTSError, OpenAICompatibleEngine
from .tiny_voca import TinyVocaEngine

log = logging.getLogger(__name__)

# Register new built-in models here: name -> factory. Creating an engine must be
# cheap; the weights are only read by `load`.
ENGINES: dict[str, Callable[[], TTSEngine]] = {
    "tiny-voca-arabic-v2.1": lambda: TinyVocaEngine(
        name="tiny-voca-arabic-v2.1",
        repo_id="oddadmix/tiny-voca-arabic-v2.1",
    ),
    "habibi-tts": lambda: HabibiEngine(name="habibi-tts"),
}


@dataclass
class Download:
    total_bytes: int | None
    thread: Thread | None = None
    error: str | None = None

    @property
    def is_running(self) -> bool:
        return self.thread is not None and self.thread.is_alive()


_instances: dict[str, TTSEngine] = {}
_loaded: set[str] = set()
_load_locks: dict[str, Lock] = {name: Lock() for name in ENGINES}
_downloads: dict[str, Download] = {}
_lock = Lock()


def list_models() -> list[str]:
    return list(ENGINES)


def peek_engine(name: str) -> TTSEngine:
    """The engine without downloading or loading anything."""
    if name not in ENGINES:
        raise UnknownModelError(name)
    with _lock:
        if name not in _instances:
            _instances[name] = ENGINES[name]()
        return _instances[name]


def ensure_ready(name: str) -> None:
    """Raise unless `get_engine` can serve the model without a long download."""
    engine = peek_engine(name)
    if name in _loaded:
        return
    reason = engine.unavailable_reason()
    if reason:
        raise ModelUnavailableError(f"{engine.label} is unavailable: {reason}")
    if not engine.auto_download and not engine.is_downloaded():
        raise ModelNotReadyError(
            f"{engine.label} is not downloaded yet. Download it in Settings."
        )


def get_engine(name: str) -> TTSEngine:
    ensure_ready(name)
    engine = peek_engine(name)
    with _load_locks[name]:
        if name not in _loaded:
            if not engine.is_downloaded():
                engine.download()
            engine.load()
            _loaded.add(name)
    return engine


def _total_bytes(engine: TTSEngine) -> int | None:
    from huggingface_hub import HfApi

    try:
        return sum(
            sibling.size or 0
            for source in engine.sources
            for sibling in HfApi().model_info(source.repo_id, files_metadata=True).siblings
            if any(fnmatch(sibling.rfilename, pattern) for pattern in source.patterns)
        )
    except Exception:
        log.warning("Could not read the size of %s", engine.name, exc_info=True)
        return engine.size_bytes


def _downloaded_bytes(engine: TTSEngine) -> int:
    """Bytes on disk, including the partial files of a running download."""
    total = 0
    for source in engine.sources:
        for path in (models_dir() / source.folder).rglob("*"):
            try:
                if path.is_file():
                    total += path.stat().st_size
            except OSError:  # renamed while we were looking
                continue
    return total


def _run_download(engine: TTSEngine, download: Download) -> None:
    try:
        download.total_bytes = _total_bytes(engine) or download.total_bytes
        engine.download()
    except Exception as exc:
        log.exception("Download of %s failed", engine.name)
        download.error = str(exc) or exc.__class__.__name__


def start_download(name: str) -> None:
    """Download in the background. Does nothing if present or already running."""
    engine = peek_engine(name)
    reason = engine.unavailable_reason()
    if reason:
        raise ModelUnavailableError(f"{engine.label} is unavailable: {reason}")
    with _lock:
        current = _downloads.get(name)
        if (current and current.is_running) or engine.is_downloaded():
            return
        download = Download(total_bytes=engine.size_bytes)
        download.thread = Thread(
            target=_run_download, args=(engine, download), daemon=True
        )
        _downloads[name] = download
        download.thread.start()


@dataclass(frozen=True)
class ModelState:
    engine: TTSEngine
    status: str  # unavailable | not_downloaded | downloading | ready | loaded | error
    progress: float | None = None
    error: str | None = None
    unavailable_reason: str | None = None


def model_state(name: str) -> ModelState:
    engine = peek_engine(name)
    if name in _loaded:
        return ModelState(engine, "loaded")
    reason = engine.unavailable_reason()
    if reason:
        return ModelState(engine, "unavailable", unavailable_reason=reason)
    download = _downloads.get(name)
    if download and download.is_running:
        done = _downloaded_bytes(engine) / (download.total_bytes or 1)
        return ModelState(engine, "downloading", progress=round(min(done, 0.99), 3))
    if engine.is_downloaded():
        return ModelState(engine, "ready")
    if download and download.error:
        return ModelState(engine, "error", error=download.error)
    return ModelState(engine, "not_downloaded")


def local_engine(base_url: str, model: str, voice: str) -> TTSEngine:
    """A model served on this machine. Not cached: it holds no weights."""
    return OpenAICompatibleEngine(base_url=base_url, model=model, voice=voice)


__all__ = [
    "LocalTTSError",
    "ModelNotReadyError",
    "ModelState",
    "ModelUnavailableError",
    "TTSEngine",
    "UnknownModelError",
    "VoiceInfo",
    "ensure_ready",
    "get_engine",
    "list_models",
    "local_engine",
    "model_state",
    "peek_engine",
    "start_download",
]
