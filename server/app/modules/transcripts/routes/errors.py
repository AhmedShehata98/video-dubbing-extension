import requests
from fastapi import HTTPException

from ..models import TranscriptError


def to_http_error(exc: Exception) -> HTTPException:
    """Map provider/service exceptions to an HTTP error."""

    if isinstance(exc, NotImplementedError):
        status, code = 501, "not_supported"
    elif isinstance(exc, ValueError):
        status, code = 400, "invalid_request"
    elif isinstance(exc, requests.HTTPError):
        upstream = exc.response.status_code if exc.response is not None else 502
        status = upstream if upstream in (401, 403, 404) else 502
        code = "upstream_error"
    elif isinstance(exc, requests.RequestException):
        status, code = 502, "upstream_unreachable"
    else:
        # e.g. youtube_transcript_api errors (no transcript / disabled)
        status, code = 404, "transcript_unavailable"

    return HTTPException(
        status_code=status,
        detail=TranscriptError(
            code=code, message=str(exc) or exc.__class__.__name__
        ).model_dump(),
    )
