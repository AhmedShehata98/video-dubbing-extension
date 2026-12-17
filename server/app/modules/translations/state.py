from typing import TypedDict

from app.modules.transcripts.models import TranscriptSegment


class TranslationState(TypedDict, total=False):
    # Input
    segments: list[TranscriptSegment]
    source_language: str
    target_language: str
    # Latest version of the dialogue, one line per segment
    lines: list[str]
