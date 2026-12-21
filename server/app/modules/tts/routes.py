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


def _unknown_model(name: str) -> HTTPException:
    return _http(
        404,
        "model_not_found",
        f"Unknown model {name!r}. Available: {engines.list_models()}",
    )


def _model_info(name: str) -> ModelInfo:
    state = engines.model_state(name)
    engine = state.engine
    loaded = state.status == "loaded"
    return ModelInfo(
        name=name,
        label=engine.label,
        status=state.status,
        progress=state.progress,
        size_bytes=engine.size_bytes,
        license=engine.license,
        note=engine.note,
        device=engine.device if loaded else None,
        error=state.error,
        unavailable_reason=state.unavailable_reason,
        loaded=loaded,
        sample_rate=engine.sample_rate if loaded else None,
        voices=[VoiceOut(id=v.id, name=v.name) for v in engine.voices],
    )


@router.get("/models", response_model=list[ModelInfo])
def list_models() -> list[ModelInfo]:
    """Every built-in model and whether it is downloaded. Loads nothing."""
    return [_model_info(name) for name in engines.list_models()]


@router.post("/models/{name}/download", response_model=ModelInfo, status_code=202)
def download_model(name: str) -> ModelInfo:
    """Start downloading a model; poll `GET /tts/models` for progress."""
    try:
        engines.start_download(name)
    except engines.UnknownModelError:
        raise _unknown_model(name)
    except engines.ModelUnavailableError as exc:
        raise _http(409, "model_unavailable", str(exc))
    return _model_info(name)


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
        raise _unknown_model(request.model)
    except engines.ModelNotReadyError as exc:
        raise _http(409, "model_not_ready", str(exc))
    except engines.ModelUnavailableError as exc:
        raise _http(409, "model_unavailable", str(exc))
    except Exception as exc:
        raise _http(502, "tts_failed", f"Could not load model: {exc}")

    try:
        return TTSResponse(success=True, data=synthesize_segments(engine, request))
    except ValueError as exc:
        raise _http(400, "invalid_request", str(exc))
    except Exception as exc:
        raise _http(500, "tts_failed", str(exc) or exc.__class__.__name__)
