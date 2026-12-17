from functools import lru_cache
from typing import Iterator

import requests
from fastapi import Header, HTTPException

from .models import TranscriptError
from .providers.udemy import UdemyProvider
from .providers.youtube import YouTubeProvider
from .service import TranscriptService


@lru_cache
def get_youtube_service() -> TranscriptService:
    return TranscriptService(providers=[YouTubeProvider()])


def get_udemy_service(
    x_udemy_access_token: str | None = Header(
        default=None,
        description="Udemy access token of an enrolled user",
    ),
) -> Iterator[TranscriptService]:
    """Build a per-request service whose UdemyProvider holds an
    authenticated session. Credentials are never shared between requests."""

    if not x_udemy_access_token:
        raise HTTPException(
            status_code=401,
            detail=TranscriptError(
                code="missing_credentials",
                message="X-Udemy-Access-Token header is required",
            ).model_dump(),
        )

    session = requests.Session()
    session.cookies.set(
        "access_token", x_udemy_access_token, domain=".udemy.com"
    )
    session.headers["Authorization"] = f"Bearer {x_udemy_access_token}"

    try:
        yield TranscriptService(providers=[UdemyProvider(session)])
    finally:
        session.close()
