import importlib.util
import json
import re
import sys
from pathlib import Path

import numpy as np

from .base import ModelSource, TTSEngine, VoiceInfo, models_dir, normalize_peak

GAP_SECONDS = 0.08
_SPLIT = re.compile(r"(?<=[.!?؟،,;؛:…])\s+")


# Known before the download; `load` replaces them with the model's own list.
VOICES = ("a000", "am6", "nf2", "nm2", "sf1", "sm3", "pf4", "pm2")


class TinyVocaEngine(TTSEngine):
    """oddadmix/tiny-voca-arabic ONNX model (24 kHz, 8 voices).

    The CATT diacritizer is intentionally bypassed: input text is trusted
    to be already diacritized (the translation step adds tashkeel).
    """

    label = "Tiny Voca"
    size_bytes = 21_400_000
    note = "Small and fast. Runs on any computer."
    auto_download = True

    def __init__(self, name: str, repo_id: str):
        super().__init__()
        self.name = name
        self.sources = (
            ModelSource(repo_id, ("onnx/*", "code/*", "config.json"), name),
        )
        self.required_files = tuple(
            f"{name}/{path}"
            for path in (
                "onnx/model.onnx",
                "onnx/model.json",
                "code/text.py",
                "code/numbers.py",
                "code/arabic_frontend.py",
            )
        )
        self.voices = [VoiceInfo(i, n) for i, n in enumerate(VOICES)]
        self.device = "cpu"
        self.sample_rate = 24000
        self.max_tokens = 512
        self.session = None
        self._phonemize = None
        self._expand_numbers = None

    def load(self) -> None:
        import onnxruntime as ort

        root = models_dir() / self.name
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
        return normalize_peak(np.concatenate(parts))
