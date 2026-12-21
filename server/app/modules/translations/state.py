from typing import TypedDict

from app.modules.transcripts.models import TranscriptSegment

from .models import VideoContext


class TranslationState(TypedDict, total=False):
    # Input: one batch of segments
    segments: list[TranscriptSegment]
    source_language: str
    target_language: str
    title: str | None
    # What the video is about, shared by all its batches
    context: VideoContext
    # Dialogue for the batch, one line per segment
    lines: list[str]
