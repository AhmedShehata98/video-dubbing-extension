from app.cancellation import raise_if_cancelled

from .graph import translation_graph
from .models import TranslatedSegment, TranslationRequest, TranslationResult
from .nodes.common import BATCH_SIZE


def translate(request: TranslationRequest) -> TranslationResult:
    # Each batch is written and (for Arabic) diacritized before the next one.
    lines: list[str] = []
    context = None  # extracted from the first batch
    for start in range(0, len(request.segments), BATCH_SIZE):
        raise_if_cancelled()
        state = translation_graph.invoke({
            "segments": request.segments[start : start + BATCH_SIZE],
            "source_language": request.source_language,
            "target_language": request.target_language.value,
            "title": request.title,
            "context": context,
        })
        context = state["context"]
        lines.extend(state["lines"])

    return TranslationResult(
        source_language=request.source_language,
        target_language=request.target_language,
        segments=[
            TranslatedSegment(text=t, start=s.start, duration=s.duration)
            for t, s in zip(lines, request.segments, strict=True)
        ],
    )
