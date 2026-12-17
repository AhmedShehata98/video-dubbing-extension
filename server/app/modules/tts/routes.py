from fastapi import APIRouter, HTTPException

from . import engines
from .schemas import ModelInfo, TTSError, TTSRequest, TTSResponse, VoiceOut
from .service import synthesize_segments

router = APIRouter(prefix="/tts", tags=["tts"])


def _http(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status,
        detail=TTSError(code=code, message=message).model_dump(),
    )


@router.get("/models", response_model=list[ModelInfo])
def list_models(load: bool = False) -> list[ModelInfo]:
    """List registered models. `load=true` loads each one (downloading on
    first use) so its voices are reported."""
    result = []
    for name in engines.list_models():
        loaded = name in engines._loaded
        engine = None
        if loaded or load:
            try:
                engine = engines.get_engine(name)
            except Exception as exc:
                raise _http(502, "tts_failed", f"{name}: {exc}")
        result.append(
            ModelInfo(
                name=name,
                loaded=engine is not None,
                sample_rate=engine.sample_rate if engine else None,
                voices=[VoiceOut(id=v.id, name=v.name) for v in engine.voices]
                if engine
                else [],
            )
        )
    return result


@router.post("", response_model=TTSResponse)
def synthesize(request: TTSRequest) -> TTSResponse:
    if request.provider:
        engine = engines.local_engine(
            request.provider.base_url, request.provider.model, str(request.voice)
        )
        try:
            return TTSResponse(success=True, data=synthesize_segments(engine, request))
        except engines.LocalTTSError as exc:
            raise _http(502, "tts_failed", str(exc))

    try:
        engine = engines.get_engine(request.model)
    except engines.UnknownModelError:
        raise _http(
            404,
            "model_not_found",
            f"Unknown model {request.model!r}. Available: {engines.list_models()}",
        )
    except Exception as exc:
        raise _http(502, "tts_failed", f"Could not load model: {exc}")

    try:
        return TTSResponse(success=True, data=synthesize_segments(engine, request))
    except ValueError as exc:
        raise _http(400, "invalid_request", str(exc))
    except Exception as exc:
        raise _http(500, "tts_failed", str(exc) or exc.__class__.__name__)
