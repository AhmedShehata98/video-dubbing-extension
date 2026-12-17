from fastapi import APIRouter, HTTPException

from .models import TranslationRequest, TranslationResponse
from .service import translate

router = APIRouter(prefix="/translate", tags=["translate"])


@router.post("", response_model=TranslationResponse)
def translate_segments_route(request: TranslationRequest) -> TranslationResponse:
    if request.source_language == request.target_language:
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_request", "message": "source and target language must differ"},
        )
    try:
        return TranslationResponse(success=True, data=translate(request))
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail={"code": "translation_failed", "message": str(exc) or exc.__class__.__name__},
        )
