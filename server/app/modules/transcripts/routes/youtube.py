from fastapi import APIRouter, Depends, Query

from ..dependencies import get_youtube_service
from ..models import (
    TranscriptLanguage,
    TranscriptRequest,
    TranscriptResponse,
)
from ..service import TranscriptService
from .errors import to_http_error

router = APIRouter(prefix="/youtube", tags=["transcript:youtube"])


@router.post("", response_model=TranscriptResponse)
def fetch_transcript(
    request: TranscriptRequest,
    service: TranscriptService = Depends(get_youtube_service),
) -> TranscriptResponse:
    try:
        return TranscriptResponse(
            success=True, data=service.fetch(request)
        )
    except Exception as exc:
        raise to_http_error(exc) from exc


@router.get("/languages", response_model=list[TranscriptLanguage])
def list_languages(
    url: str = Query(..., description="youtube video URL"),
    service: TranscriptService = Depends(get_youtube_service),
) -> list[TranscriptLanguage]:
    try:
        return service.get_languages(url)
    except Exception as exc:
        raise to_http_error(exc) from exc
