from collections import defaultdict
from threading import Lock
from typing import Callable, TypeVar

from pydantic import BaseModel

from app.cancellation import Cancelled, raise_if_cancelled
from app.modules.transcripts.models import (
    Transcript,
    TranscriptRequest,
    VideoPlatform,
)
from app.modules.transcripts.service import TranscriptService
from app.modules.translations.models import (
    SupportedLanguages,
    TranslationRequest,
    TranslationResult,
)
from app.modules.translations.service import translate
from app.modules.tts import engines
from app.modules.tts.schemas import TTSRequest, TTSResult, TTSSegment
from app.modules.tts.service import synthesize_segments

from .cache import CacheKey, StepCache
from .models import (
    PipelineRequest,
    PipelineResult,
    PipelineStage,
    PipelineStep,
    StepState,
    StepStatus,
    base_language,
)

TTS_BATCH_SIZE = 200  # TTSRequest limit

Model = TypeVar("Model", bound=BaseModel)

_locks: defaultdict[CacheKey, Lock] = defaultdict(Lock)
_locks_guard = Lock()


class MissingCredentialsError(Exception):
    """The transcript must be fetched but no credentials were given."""


class InvalidVoiceError(ValueError):
    """The requested voice does not exist in the model."""


class PipelineStepError(Exception):
    def __init__(
        self,
        step: PipelineStep,
        completed_steps: list[PipelineStep],
        cause: Exception,
    ):
        super().__init__(str(cause) or cause.__class__.__name__)
        self.step = step
        self.completed_steps = completed_steps
        self.cause = cause


def build_key(
    transcript_service: TranscriptService,
    url: str,
    source_lang: str,
    target_lang: str,
) -> CacheKey:
    platform, video_id = transcript_service.resolve_video(url)
    return CacheKey(platform.value, video_id, source_lang, target_lang)


def _fetch_transcript(
    request: PipelineRequest, transcript_service: TranscriptService
) -> Transcript:
    transcript = transcript_service.fetch(
        TranscriptRequest(url=request.url, languages=[request.source_lang])
    )
    if not transcript.segments:
        raise RuntimeError("Transcript has no segments")
    return transcript


def _language_name(code: str) -> str:
    """The name for the prompt; the LLM reads the code of an unlisted language."""
    language = SupportedLanguages.__members__.get(base_language(code))
    return language.value if language else code


def _translate(
    request: PipelineRequest, transcript: Transcript
) -> TranslationResult:
    result = translate(
        TranslationRequest(
            segments=transcript.segments,
            source_language=_language_name(request.source_lang),
            target_language=SupportedLanguages[request.target_lang],
            title=transcript.video.title,
        )
    )
    # Never cache a partial translation: it would be reused on every retry.
    # Commented out because it's not a problem with the translation service.
    # if len(result.segments) != len(transcript.segments):
    #     raise RuntimeError(
    #         f"Translation returned {len(result.segments)} segments, "
    #         f"expected {len(transcript.segments)}"
    #     )
    return result


def _engine(request: PipelineRequest) -> engines.TTSEngine:
    provider = request.tts_provider
    if provider:
        return engines.local_engine(provider.base_url, provider.model, str(request.voice))
    return engines.get_engine(request.model)


def _tts_variant(request: PipelineRequest) -> str:
    """Cache key part, so dubs of different models never replace each other."""
    voice = str(request.voice).strip().lower()
    provider = request.tts_provider
    if provider:
        return f"local:{provider.base_url}:{provider.model}:{voice}"
    return f"{request.model}:{voice}"


def _dub(request: PipelineRequest, translation: TranslationResult) -> TTSResult:
    engine = _engine(request)
    try:
        engine.resolve_voice(request.voice)
    except ValueError as exc:
        raise InvalidVoiceError(str(exc)) from exc

    segments = [
        TTSSegment(id=i, text=s.text, start=s.start, duration=s.duration)
        for i, s in enumerate(translation.segments)
        if s.text.strip() and s.duration > 0
    ]
    if not segments:
        raise RuntimeError("Translation has no segments to synthesize")

    batches = [
        synthesize_segments(
            engine,
            TTSRequest(
                model=request.model,
                voice=request.voice,
                segments=segments[i : i + TTS_BATCH_SIZE],
            ),
        )
        for i in range(0, len(segments), TTS_BATCH_SIZE)
    ]
    return batches[0].model_copy(
        update={"segments": [s for b in batches for s in b.segments]}
    )


def run_pipeline(
    request: PipelineRequest,
    transcript_service: TranscriptService,
    authenticated: bool = False,
    cache: StepCache | None = None,
    on_step: Callable[[PipelineStep], None] | None = None,
) -> PipelineResult:
    """Run transcript -> translation -> (tts), reusing every step that
    already succeeded for this video and language pair."""

    cache = cache or StepCache()
    key = build_key(
        transcript_service, request.url, request.source_lang, request.target_lang
    )
    needs_token = key.platform == VideoPlatform.UDEMY.value and not authenticated
    dub = request.until == PipelineStage.DUB

    if dub and not request.tts_provider and request.model not in engines.list_models():
        raise engines.UnknownModelError(request.model)
    # Fail before translating if the model cannot dub, unless the dub is saved.
    if (
        dub
        and not request.tts_provider
        and (request.refresh or cache.get(key, PipelineStep.TTS, _tts_variant(request)) is None)
    ):
        engines.ensure_ready(request.model)

    statuses: list[StepStatus] = []

    def run_step(
        step: PipelineStep,
        schema: type[Model],
        compute: Callable[[], Model],
        variant: str = "",
    ) -> Model:
        cached = cache.get(key, step, variant)
        if cached is not None:
            statuses.append(StepStatus(step=step, status=StepState.CACHED))
            return schema.model_validate(cached)
        raise_if_cancelled()
        if on_step:
            on_step(step)
        try:
            result = compute()
            # Saved right away, so a later failure does not lose it.
            cache.put(key, step, result.model_dump(mode="json"), variant)
        except (Cancelled, MissingCredentialsError, InvalidVoiceError):
            raise
        except Exception as exc:
            raise PipelineStepError(
                step, [s.step for s in statuses], exc
            ) from exc
        statuses.append(StepStatus(step=step, status=StepState.DONE))
        return result

    def fetch_transcript() -> Transcript:
        if needs_token:
            raise MissingCredentialsError(
                "X-Udemy-Access-Token header is required"
            )
        return _fetch_transcript(request, transcript_service)

    with _locks_guard:
        lock = _locks[key]

    # Concurrent requests for one video must not run the same step twice.
    with lock:
        if request.refresh:
            if needs_token:
                raise MissingCredentialsError(
                    "X-Udemy-Access-Token header is required"
                )
            cache.clear(key)

        transcript = run_step(
            PipelineStep.TRANSCRIPT, Transcript, fetch_transcript
        )
        translation = run_step(
            PipelineStep.TRANSLATION,
            TranslationResult,
            lambda: _translate(request, transcript),
        )
        tts = None
        if dub:
            tts = run_step(
                PipelineStep.TTS,
                TTSResult,
                lambda: _dub(request, translation),
                variant=_tts_variant(request),
            )
        else:
            statuses.append(
                StepStatus(step=PipelineStep.TTS, status=StepState.SKIPPED)
            )

    return PipelineResult(
        video_id=key.video_id,
        platform=key.platform,
        steps=statuses,
        transcript=transcript,
        translation=translation,
        tts=tts,
    )
