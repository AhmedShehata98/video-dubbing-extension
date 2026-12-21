from enum import StrEnum

from pydantic import BaseModel, Field

from app.modules.transcripts.models import TranscriptSegment


class SupportedLanguages(StrEnum):
    ar = "Arabic"
    en = "English"
    fr = "French"
    de = "German"
    it = "Italian"
    es = "Spanish"
    pt = "Portuguese"
    ru = "Russian"


class TranslationRequest(BaseModel):
    """Segments to translate, passed to the LangChain LLM."""
    segments: list[TranscriptSegment] = Field(min_length=1)
    source_language: str = Field(min_length=2)
    target_language: SupportedLanguages
    title: str | None = None


class TranslatedSegment(BaseModel):
    text: str
    start: float = Field(ge=0)
    duration: float = Field(ge=0)


class TranslationResult(BaseModel):
    source_language: str
    target_language: SupportedLanguages
    segments: list[TranslatedSegment] = Field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(s.text for s in self.segments)


class TranslationResponse(BaseModel):
    success: bool
    data: TranslationResult | None = None


class VideoContext(BaseModel):
    """Structured LLM output: what the video is about."""
    subject: str
    category: str
    terminology: list[str] = Field(
        description="Terms to keep in the source language instead of translating"
    )


class DialogueLine(BaseModel):
    index: int
    text: str


class LLMTranslationOutput(BaseModel):
    """Structured LLM output: one line per input segment."""
    lines: list[DialogueLine] = Field(
        description="One line for each input segment, keeping the input index"
    )
