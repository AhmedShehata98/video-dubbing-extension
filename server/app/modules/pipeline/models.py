import re
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator, model_validator

from app.modules.transcripts.models import Transcript
from app.modules.translations.models import SupportedLanguages, TranslationResult
from app.modules.tts.schemas import LocalTTSProvider, TTSResult, default_model


class PipelineStage(StrEnum):
    TRANSLATE = "translate"
    DUB = "dub"


class PipelineStep(StrEnum):
    TRANSCRIPT = "transcript"
    TRANSLATION = "translation"
    TTS = "tts"


class StepState(StrEnum):
    CACHED = "cached"
    DONE = "done"
    SKIPPED = "skipped"


def check_language(code: str) -> str:
    if code not in SupportedLanguages.__members__:
        raise ValueError(
            f"Unsupported language {code!r}. "
            f"Supported: {list(SupportedLanguages.__members__)}"
        )
    return code


def check_source_language(code: str) -> str:
    """Any caption language can be translated from, not only the supported targets."""
    if not re.fullmatch(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{1,8})*", code):
        raise ValueError(f"Invalid language code {code!r}")
    return code


def base_language(code: str) -> str:
    """'es-419' -> 'es'."""
    return code.split("-")[0].lower()


class PipelineRequest(BaseModel):
    url: str
    source_lang: str = "en"
    target_lang: str
    until: PipelineStage = PipelineStage.TRANSLATE
    model: str = Field(default_factory=default_model)
    voice: str | int | None = None
    tts_provider: LocalTTSProvider | None = Field(
        default=None, description="Dub with a local TTS server instead of `model`"
    )
    refresh: bool = Field(default=False, description="Discard the cached steps first")
    job_id: str | None = Field(
        default=None,
        max_length=64,
        description="Client-chosen id for reading this run's progress",
    )

    _source = field_validator("source_lang")(check_source_language)
    _target = field_validator("target_lang")(check_language)

    @model_validator(mode="after")
    def validate_request(self):
        if base_language(self.source_lang) == self.target_lang:
            raise ValueError("source and target language must differ")
        if self.until == PipelineStage.DUB and self.voice is None:
            raise ValueError("'voice' is required when until='dub'")
        return self


class StepStatus(BaseModel):
    step: PipelineStep
    status: StepState


class PipelineResult(BaseModel):
    video_id: str
    platform: str
    steps: list[StepStatus]
    transcript: Transcript
    translation: TranslationResult | None = None
    tts: TTSResult | None = None


class PipelineProgress(BaseModel):
    step: PipelineStep | None = Field(
        description="Step being computed; null before the first one and after the run"
    )


class PipelineResponse(BaseModel):
    success: bool
    data: PipelineResult | None = None
