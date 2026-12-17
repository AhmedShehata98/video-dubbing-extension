from enum import Enum
from pydantic import BaseModel, Field


class VideoPlatform(str, Enum):
    YOUTUBE = "youtube"
    UDEMY = "udemy"


class TranscriptSource(str, Enum):
    MANUAL = "manual"
    AUTO_GENERATED = "auto_generated"
    SPEECH_TO_TEXT = "speech_to_text"
    UNKNOWN = "unknown"


class TranscriptFormat(str, Enum):
    JSON = "json"
    TEXT = "text"
    SRT = "srt"
    VTT = "vtt"


class TranscriptSegment(BaseModel):
    text: str
    start: float = Field(ge=0)
    duration: float = Field(ge=0)

    @property
    def end(self) -> float:
        return self.start + self.duration


class TranscriptLanguage(BaseModel):
    name: str
    code: str
    is_generated: bool = False
    is_translatable: bool = False


class VideoMetadata(BaseModel):
    id: str
    url: str
    platform: VideoPlatform
    title: str | None = None
    duration: float | None = None
    course_id: str | None = None


class Transcript(BaseModel):
    video: VideoMetadata
    language: TranscriptLanguage
    source: TranscriptSource
    segments: list[TranscriptSegment] = Field(
        default_factory=list
    )

    @property
    def text(self) -> str:
        return " ".join(
            segment.text for segment in self.segments
        )


class TranscriptRequest(BaseModel):
    url: str
    languages: list[str] = Field(
        default_factory=lambda: ["en"]
    )
    translate_to: str | None = None
    format: TranscriptFormat = TranscriptFormat.JSON
    allow_generated: bool = True


class TranscriptError(BaseModel):
    code: str
    message: str


class TranscriptResponse(BaseModel):
    success: bool
    data: Transcript | None = None
    error: TranscriptError | None = None