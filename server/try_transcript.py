"""Run from the IDE or `python try_transcript.py` (any cwd works)."""
from pprint import pprint

import requests

from app.modules.transcripts.models import TranscriptRequest
from app.modules.transcripts.providers.udemy import UdemyProvider
from app.modules.transcripts.providers.youtube import YouTubeProvider
from app.modules.transcripts.service import TranscriptService

service = TranscriptService(
    providers=[UdemyProvider(requests.Session()), YouTubeProvider()]
)
pprint(
    service.fetch(
        TranscriptRequest(
            url="https://www.youtube.com/watch?v=q90cWKfItQU",
            languages=["en", "ar"],
        )
    )
)
