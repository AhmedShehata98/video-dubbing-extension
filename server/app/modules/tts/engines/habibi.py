import importlib.util
import re
from functools import lru_cache
from importlib.resources import files
from os import getenv

import numpy as np
import soundfile as sf

from .base import (
    ModelSource,
    TTSEngine,
    VoiceInfo,
    models_dir,
    normalize_peak,
)

SAMPLE_RATE = 24000
HOP_LENGTH = 256
GAP_SECONDS = 0.08
# Longest reference plus generated audio the model handles well.
MAX_WINDOW_SECONDS = 22
_HARAKAT = re.compile(r"[\u064B-\u0652\u0670]")

# (voice, the clip's own dialect id, bundled clip, its transcript), from habibi_tts/assets/README.md.
VOICES = (
    ("MSA", "MSA", "MSA.mp3", "كان اللعيب حاضرًا في العديد من الأنشطة والفعاليات المرتبطة بكأس العالم، مما سمح للجماهير بالتفاعل معه والتقاط الصور التذكارية."),
    ("Najdi", "SAU", "Najdi.wav", "تكفى طمني انا اليوم ماني بنايم ولا هو بداخل عيني النوم الين اتطمن عليه."),
    ("Hijazi", "SAU", "Hijazi.wav", "ابغاك تحقق معاه بس بشكل ودي لانه سلطان يمر بظروف صعبة شوية."),
    ("Gulf", "SAU", "Gulf.wav", "وين تو الناس متى تصحى ومتى تفطر وتغير يبيلك ساعة يعني بالله تروح الشغل الساعة عشره."),
    ("UAE", "UAE", "UAE.wav", "قمنا نشتريها بشكل متكرر أو لما نلقى ستايل يعجبنا وحياناً هذا الستايل ما نحبه."),
    ("ALG", "ALG", "ALG.wav", "أنيا هكا باغية ناكل هكا أني ن نشوف فيها الحاجة هذيكا."),
    ("IRQ", "IRQ", "IRQ.wav", "يعني ااا ما نقدر ناخذ وقت أكثر، ااا لأنه شروط كلش يحتاجلها وقت."),
    ("EGY", "EGY", "EGY.mp3", "ايه الكلام. بقولك ايه. استخدم صوتي في المحادثات. استخدمه هيعجبك اوي."),
    ("MAR", "MAR", "MAR.mp3", "إذا بغيتي شي صوت باللهجة المغربية للإعلانات ديالك هذا أحسن واحد غادي تلقاه."),
)


@lru_cache(maxsize=1)
def _unavailable_reason() -> str | None:
    missing = [
        module
        for module in ("torch", "torchaudio", "f5_tts", "habibi_tts")
        if importlib.util.find_spec(module) is None
    ]
    if missing:
        return (
            f"Missing Python packages: {', '.join(missing)}. "
            "Install server/requirements-habibi.txt."
        )
    import torch

    if not torch.cuda.is_available():
        return "Needs an NVIDIA GPU and the CUDA build of torch."
    return None


def target_seconds(
    ref_seconds: float, ref_text: str, text: str, speed: float
) -> float:
    """Total length (reference + speech) to ask the model for.

    The model estimates length from the number of bytes, so harakat would
    make it speak ~1.7x too slowly. They are left out of the estimate only.
    """
    ref_bytes = len(ref_text.encode("utf-8")) + 1  # the model appends a space
    text_bytes = len(_HARAKAT.sub("", text).encode("utf-8"))
    if text_bytes < 10:  # very short text needs more time per character
        speed = 0.3
    return ref_seconds + ref_seconds / ref_bytes * text_bytes / speed


class HabibiEngine(TTSEngine):
    """SWivid/Habibi-TTS, an F5-TTS fine-tune for Arabic (24 kHz).

    It clones the voice of a reference clip, so the bundled clips are the
    voices. The translation is Modern Standard Arabic, so every voice is
    conditioned on the MSA dialect id.
    """

    label = "Habibi-TTS"
    size_bytes = 1_403_000_000
    license = "CC-BY-NC-SA-4.0 (non-commercial)"
    note = "Higher quality, slower. Needs an NVIDIA GPU."
    sources = (
        ModelSource("SWivid/Habibi-TTS", ("Unified/*",), "habibi-tts"),
        ModelSource(
            "charactr/vocos-mel-24khz",
            ("config.yaml", "pytorch_model.bin"),
            "vocos-mel-24khz",
        ),
    )
    required_files = (
        "habibi-tts/Unified/model_200000.safetensors",
        "habibi-tts/Unified/vocab.txt",
        "vocos-mel-24khz/config.yaml",
        "vocos-mel-24khz/pytorch_model.bin",
    )

    def __init__(self, name: str):
        super().__init__()
        self.name = name
        self.sample_rate = SAMPLE_RATE
        self.voices = [VoiceInfo(i, v[0]) for i, v in enumerate(VOICES)]
        self.nfe_step = int(getenv("HABIBI_NFE_STEP") or 32)
        # Set HABIBI_OWN_DIALECT=1 to condition each voice on its own dialect.
        self.own_dialect = getenv("HABIBI_OWN_DIALECT") == "1"
        # Harakat are rare in training speech; HABIBI_KEEP_HARAKAT=1 keeps them.
        self.keep_harakat = getenv("HABIBI_KEEP_HARAKAT") == "1"
        self._model = None
        self._vocoder = None
        self._refs: list = []

    def unavailable_reason(self) -> str | None:
        return _unavailable_reason()

    def load(self) -> None:
        import torch
        import torchaudio.functional as audio_functional
        from f5_tts.infer.utils_infer import load_model, load_vocoder
        from hydra.utils import get_class
        from omegaconf import OmegaConf

        root = models_dir()
        config = OmegaConf.load(str(files("f5_tts").joinpath("configs/F5TTS_v1_Base.yaml")))
        self._model = load_model(
            get_class(f"f5_tts.model.{config.model.backbone}"),
            config.model.arch,
            str(root / "habibi-tts/Unified/model_200000.safetensors"),
            mel_spec_type="vocos",
            vocab_file=str(root / "habibi-tts/Unified/vocab.txt"),
            device="cuda",
        )
        self._vocoder = load_vocoder(
            "vocos",
            is_local=True,
            local_path=str(root / "vocos-mel-24khz"),
            device="cuda",
        )

        assets = files("habibi_tts").joinpath("assets")
        self._refs = []
        for _, _, filename, _ in VOICES:
            wave, rate = sf.read(str(assets.joinpath(filename)), dtype="float32", always_2d=True)
            audio = torch.from_numpy(wave.mean(axis=1))
            if rate != SAMPLE_RATE:
                audio = audio_functional.resample(audio, rate, SAMPLE_RATE)
            tail = torch.zeros(SAMPLE_RATE // 20)  # 50 ms of silence
            self._refs.append(torch.cat([audio, tail]).unsqueeze(0))
        self.device = "cuda"

    def synthesize(self, text: str, voice_id: int, speed: float = 1.0) -> np.ndarray:
        from habibi_tts.infer.utils_infer import chunk_text, infer_batch_process
        from habibi_tts.model.utils import dialect_id_map

        if not self.keep_harakat:
            text = _HARAKAT.sub("", text)
        audio = self._refs[voice_id]
        _, own_dialect, _, ref_text = VOICES[voice_id]
        dialect = own_dialect if self.own_dialect else "MSA"
        ref_seconds = audio.shape[-1] / SAMPLE_RATE
        max_bytes = int(
            len(ref_text.encode("utf-8")) / ref_seconds * (MAX_WINDOW_SECONDS - ref_seconds) * speed
        )

        parts: list[np.ndarray] = []
        gap = np.zeros(int(GAP_SECONDS * SAMPLE_RATE), np.float32)
        with self.lock:
            # One call per chunk: a fixed duration applies to a single batch.
            for chunk in chunk_text(text, max_chars=max_bytes):
                total = target_seconds(ref_seconds, ref_text, chunk, speed)
                wave, _, _ = next(
                    infer_batch_process(
                        (audio, SAMPLE_RATE),
                        ref_text,
                        [chunk],
                        self._model,
                        self._vocoder,
                        progress=None,
                        nfe_step=self.nfe_step,
                        fix_duration=max(total, ref_seconds + HOP_LENGTH / SAMPLE_RATE),
                        device="cuda",
                        dialect_id=dialect_id_map[dialect],
                    )
                )
                if parts:
                    parts.append(gap)
                parts.append(np.asarray(wave, dtype=np.float32))
        if not parts:
            raise ValueError("Text has nothing to pronounce.")
        return normalize_peak(np.concatenate(parts))
