from threading import Lock
from typing import Callable

from .base import TTSEngine, UnknownModelError, VoiceInfo
from .openai_compatible import LocalTTSError, OpenAICompatibleEngine
from .tiny_voca import TinyVocaEngine

# Register new local models here: name -> factory.
ENGINES: dict[str, Callable[[], TTSEngine]] = {
    "tiny-voca-arabic-v2.1": lambda: TinyVocaEngine(
        name="tiny-voca-arabic-v2.1",
        repo_id="oddadmix/tiny-voca-arabic-v2.1",
    ),
}

_loaded: dict[str, TTSEngine] = {}
_lock = Lock()


def list_models() -> list[str]:
    return list(ENGINES)


def get_engine(name: str) -> TTSEngine:
    if name not in ENGINES:
        raise UnknownModelError(name)
    with _lock:
        if name not in _loaded:
            engine = ENGINES[name]()
            engine.load()
            _loaded[name] = engine
        return _loaded[name]


def local_engine(base_url: str, model: str, voice: str) -> TTSEngine:
    """A model served on this machine. Not cached: it holds no weights."""
    return OpenAICompatibleEngine(base_url=base_url, model=model, voice=voice)


__all__ = [
    "LocalTTSError",
    "TTSEngine",
    "UnknownModelError",
    "VoiceInfo",
    "get_engine",
    "list_models",
    "local_engine",
]
