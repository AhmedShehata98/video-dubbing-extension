import importlib.util
import json
import re
import sys
from os import getenv
from pathlib import Path

import numpy as np

from .base import TTSEngine, VoiceInfo

PEAK = 0.95
GAP_SECONDS = 0.08
_SPLIT = re.compile(r"(?<=[.!?؟،,;؛:…])\s+")


def models_dir() -> Path:
    default = Path(__file__).resolve().parents[4] / "models"
    return Path(getenv("TTS_MODELS_DIR") or default)


class TinyVocaEngine(TTSEngine):
    """oddadmix/tiny-voca-arabic ONNX model (24 kHz, 8 voices).

    The CATT diacritizer is intentionally bypassed: input text is trusted
    to be already diacritized (the translation step adds tashkeel).
    """

    def __init__(self, name: str, repo_id: str, revision: str | None = None):
        super().__init__()
        self.name = name
        self.repo_id = repo_id
        self.revision = revision
        self.sample_rate = 24000
        self.max_tokens = 512
        self.session = None
        self._phonemize = None
        self._expand_numbers = None

    def load(self) -> None:
        import onnxruntime as ort
        from huggingface_hub import snapshot_download

        root = Path(
            snapshot_download(
                repo_id=self.repo_id,
                revision=self.revision,
                local_dir=models_dir() / self.name,
                allow_patterns=["onnx/*", "code/*", "config.json"],
            )
        )
        meta = json.loads((root / "onnx" / "model.json").read_text("utf-8"))
        self.sample_rate = int(meta["sample_rate"])
        self.max_tokens = int(meta.get("max_tokens", 512))
        self.voices = [VoiceInfo(i, n) for i, n in enumerate(meta["voices"])]

        text_mod, numbers_mod = self._load_frontend(root / "code")
        self._phonemize = text_mod.phonemize
        self._expand_numbers = numbers_mod.expand_numbers

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 4
        opts.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(root / "onnx" / "model.onnx"),
            sess_options=opts,
            providers=["CPUExecutionProvider"],
        )

    @staticmethod
    def _load_frontend(code_dir: Path):
        """Import the upstream `code/` folder as a package (it uses
        relative imports and ships no __init__.py)."""
        pkg_name = "tiny_voca_ar"
        spec = importlib.util.spec_from_file_location(
            pkg_name,
            code_dir / "__init__.py",
            submodule_search_locations=[str(code_dir)],
        )
        pkg = importlib.util.module_from_spec(spec)
        sys.modules[pkg_name] = pkg  # no __init__.py: nothing to exec

        text_mod = importlib.import_module(f"{pkg_name}.text")
        numbers_mod = importlib.import_module(f"{pkg_name}.numbers")
        af = importlib.import_module(f"{pkg_name}.arabic_frontend")
        # Skip CATT: treat input phrases as already diacritized.
        af.diacritize = lambda phrases, batch_size=32: list(phrases)
        return text_mod, numbers_mod

    def _chunks(self, text: str) -> list[str]:
        """Split text so every chunk fits in max_tokens phonemes."""
        pending = [text]
        out: list[str] = []
        while pending:
            piece = pending.pop(0).strip()
            if not piece:
                continue
            try:
                n = len(self._phonemize(piece).ids)
            except ValueError:  # nothing pronounceable
                continue
            if n <= self.max_tokens:
                out.append(piece)
                continue
            parts = [p for p in _SPLIT.split(piece) if p.strip()]
            if len(parts) == 1:  # no punctuation: split on whitespace
                words = piece.split()
                if len(words) < 2:
                    raise ValueError("Segment cannot be split to fit model limit.")
                mid = len(words) // 2
                parts = [" ".join(words[:mid]), " ".join(words[mid:])]
            pending = parts + pending
        return out

    def _run(self, piece: str, voice_id: int, speed: float) -> np.ndarray:
        ph = self._phonemize(piece)
        one = lambda v: np.array([v], dtype=np.float32)  # noqa: E731
        audio, _ = self.session.run(
            None,
            {
                "tokens": np.array([ph.ids], dtype=np.int64),
                "stress": np.array([ph.stress], dtype=np.int64),
                "voice": np.array([voice_id], dtype=np.int64),
                "speed": one(speed),
                "pitch_shift": one(0.0),
                "pitch_range": one(1.0),
            },
        )
        return np.asarray(audio[0], dtype=np.float32).reshape(-1)

    def synthesize(
        self, text: str, voice_id: int, speed: float = 1.0
    ) -> np.ndarray:
        with self.lock:
            chunks = self._chunks(self._expand_numbers(text))
            # Commented to test UI functionality.
            # if not chunks:
            #     raise ValueError("Text has nothing to pronounce.")
            gap = np.zeros(int(GAP_SECONDS * self.sample_rate), np.float32)
            parts: list[np.ndarray] = []
            for i, c in enumerate(chunks):
                if i:
                    parts.append(gap)
                parts.append(self._run(c, voice_id, speed))
        wave = np.concatenate(parts)
        peak = float(np.max(np.abs(wave))) if wave.size else 0.0
        return wave * (PEAK / peak) if peak > 0 else wave
