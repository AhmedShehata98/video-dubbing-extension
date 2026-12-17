import base64
from io import BytesIO

import numpy as np
import soundfile as sf

from app.cancellation import raise_if_cancelled

from .engines import TTSEngine
from .schemas import SynthesizedSegment, TTSRequest, TTSResult


def encode_wav(waveform: np.ndarray, sample_rate: int) -> bytes:
    buffer = BytesIO()
    sf.write(buffer, waveform, sample_rate, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


def synthesize_segments(engine: TTSEngine, request: TTSRequest) -> TTSResult:
    voice_id = engine.resolve_voice(request.voice)
    voice_name = next(v.name for v in engine.voices if v.id == voice_id)

    out: list[SynthesizedSegment] = []
    for index, seg in enumerate(request.segments):
        raise_if_cancelled()
        seg_id = seg.id if seg.id is not None else index
        try:
            wave = engine.synthesize(seg.text, voice_id, seg.speed)
        except ValueError as exc:
            raise ValueError(f"segment {seg_id}: {exc}") from exc
        out.append(
            SynthesizedSegment(
                id=seg_id,
                start=seg.start,
                end=seg.end,
                duration=round(len(wave) / engine.sample_rate, 3),
                audio_base64=base64.b64encode(
                    encode_wav(wave, engine.sample_rate)
                ).decode("ascii"),
            )
        )

    return TTSResult(
        model=engine.name,
        voice=voice_name,
        sample_rate=engine.sample_rate,
        segments=out,
    )
