from functools import partial
from typing import Iterator

import requests
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool

from app.cancellation import Cancelled, cancel_on_disconnect
from app.modules.transcripts.providers.udemy import UdemyProvider
from app.modules.transcripts.providers.youtube import YouTubeProvider
from app.modules.transcripts.routes.errors import to_http_error
from app.modules.transcripts.service import TranscriptService
from app.modules.tts import engines

from . import progress
from .cache import StepCache
from .models import (
    PipelineProgress,
    PipelineRequest,
    PipelineResponse,
    PipelineStep,
    check_language,
    check_source_language,
)
from .service import (
    InvalidVoiceError,
    MissingCredentialsError,
    PipelineStepError,
    build_key,
    run_pipeline,
)

router = APIRouter(prefix="/pipeline", tags=["pipeline"])


def get_udemy_token(
    x_udemy_access_token: str | None = Header(
        default=None,
        description="Udemy access token; needed only to fetch a Udemy transcript",
    ),
) -> str | None:
    return x_udemy_access_token


def get_transcript_service(
    token: str | None = Depends(get_udemy_token),
) -> Iterator[TranscriptService]:
    """Per-request service for both platforms; credentials are never shared."""

    session = requests.Session()
    if token:
        session.cookies.set("access_token", token, domain=".udemy.com")
        session.headers["Authorization"] = f"Bearer {token}"

    try:
        yield TranscriptService(
            providers=[YouTubeProvider(), UdemyProvider(session)]
        )
    finally:
        session.close()


def _http(status: int, code: str, message: str, **extra) -> HTTPException:
    return HTTPException(
        status_code=status,
        detail={"code": code, "message": message, **extra},
    )


def _step_error(exc: PipelineStepError) -> HTTPException:
    status = 502
    if exc.step == PipelineStep.TRANSCRIPT:
        status = to_http_error(exc.cause).status_code
    return _http(
        status,
        f"{exc.step}_failed",
        str(exc),
        failed_step=exc.step,
        completed_steps=exc.completed_steps,
    )


@router.post("", response_model=PipelineResponse)
async def run(
    request: PipelineRequest,
    connection: Request,
    token: str | None = Depends(get_udemy_token),
    service: TranscriptService = Depends(get_transcript_service),
) -> PipelineResponse:
    job_id = request.job_id
    try:
        async with cancel_on_disconnect(connection):
            result = await run_in_threadpool(
                run_pipeline,
                request,
                service,
                authenticated=bool(token),
                on_step=partial(progress.set_step, job_id) if job_id else None,
            )
        return PipelineResponse(success=True, data=result)
    except Cancelled as exc:
        # Nobody is listening; 499 only labels the access log.
        raise _http(499, "cancelled", "The client cancelled the request") from exc
    except PipelineStepError as exc:
        raise _step_error(exc) from exc
    except MissingCredentialsError as exc:
        raise _http(401, "missing_credentials", str(exc)) from exc
    except engines.UnknownModelError as exc:
        raise _http(
            404,
            "model_not_found",
            f"Unknown model {request.model!r}. Available: {engines.list_models()}",
        ) from exc
    except engines.ModelNotReadyError as exc:
        raise _http(409, "model_not_ready", str(exc)) from exc
    except engines.ModelUnavailableError as exc:
        raise _http(409, "model_unavailable", str(exc)) from exc
    except (InvalidVoiceError, ValueError) as exc:
        raise _http(400, "invalid_request", str(exc)) from exc
    finally:
        if job_id:
            progress.forget(job_id)


@router.get("/progress/{job_id}", response_model=PipelineProgress)
async def read_progress(job_id: str) -> PipelineProgress:
    return PipelineProgress(step=progress.get_step(job_id))


@router.delete("")
def clear(
    url: str = Query(..., description="video URL"),
    source_lang: str = Query("en"),
    target_lang: str = Query(...),
    service: TranscriptService = Depends(get_transcript_service),
) -> dict:
    """Forget the cached steps of one video and language pair."""

    try:
        key = build_key(
            service, url, check_source_language(source_lang), check_language(target_lang)
        )
    except ValueError as exc:
        raise _http(400, "invalid_request", str(exc)) from exc

    return {"success": True, "deleted": StepCache().clear(key)}
