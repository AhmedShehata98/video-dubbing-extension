from .graph import translation_graph
from .models import TranslatedSegment, TranslationRequest, TranslationResult


def translate(request: TranslationRequest) -> TranslationResult:
    state = translation_graph.invoke({
        "segments": request.segments,
        "source_language": request.source_language.value,
        "target_language": request.target_language.value,
    })

    return TranslationResult(
        source_language=request.source_language,
        target_language=request.target_language,
        segments=[
            TranslatedSegment(text=t, start=s.start, duration=s.duration)
            for t, s in zip(state["lines"], request.segments, strict=True)
        ],
    )
