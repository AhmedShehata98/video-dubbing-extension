import re

from urllib.parse import urlparse, parse_qs
import requests
from youtube_transcript_api import YouTubeTranscriptApi

from ..models import (
    Transcript,
    TranscriptRequest,
    TranscriptSegment,
    TranscriptLanguage,
    TranscriptSource,
    VideoMetadata,
    VideoPlatform,
)


class YouTubeProvider:

    platform = VideoPlatform.YOUTUBE

    def __init__(self):
        self.api = YouTubeTranscriptApi()

    def supports(self, url: str) -> bool:
        hostname = urlparse(url).hostname

        return hostname in {
            "youtube.com",
            "www.youtube.com",
            "m.youtube.com",
            "youtu.be"
        } or bool(re.fullmatch(r"[\w-]{11}", url))

    def _extract_video_id(self, url: str) -> str:

        if re.fullmatch(r"[\w-]{11}", url):
            return url

        parsed = urlparse(url)

        if parsed.hostname == "youtu.be":
            return parsed.path.strip("/")

        if parsed.path.startswith(
            ("/shorts/", "/embed/", "/live/")
        ):
            return parsed.path.split("/")[2]

        video_id = parse_qs(parsed.query).get("v")

        if video_id:
            return video_id[0]

        raise ValueError("Invalid YouTube URL")

    def video_id(self, url: str) -> str:
        video_id = self._extract_video_id(url)

        if not video_id:
            raise ValueError("Invalid YouTube URL")

        return video_id

    def _fetch_title(self, video_id: str) -> str | None:
        """Best effort: a missing title must not fail the transcript."""
        try:
            response = requests.get(
                "https://www.youtube.com/oembed",
                params={
                    "url": f"https://www.youtube.com/watch?v={video_id}",
                    "format": "json",
                },
                timeout=10,
            )
            response.raise_for_status()
            return response.json().get("title")
        except (requests.RequestException, ValueError):
            return None

    def get_languages(
        self,
        url: str
    ) -> list[TranscriptLanguage]:

        video_id = self._extract_video_id(url)
        transcripts = self.api.list(video_id)

        return [
            TranscriptLanguage(
                name=transcript.language,
                code=transcript.language_code,
                is_generated=transcript.is_generated,
                is_translatable=transcript.is_translatable
            )
            for transcript in transcripts
        ]

    def fetch(
        self,
        request: TranscriptRequest
    ) -> Transcript:

        video_id = self._extract_video_id(request.url)
        transcripts = self.api.list(video_id)

        if request.allow_generated:
            selected = transcripts.find_transcript(
                request.languages
            )
        else:
            selected = transcripts.find_manually_created_transcript(
                request.languages
            )

        source = (
            TranscriptSource.AUTO_GENERATED
            if selected.is_generated
            else TranscriptSource.MANUAL
        )

        if (
            request.translate_to
            and request.translate_to != selected.language_code
        ):
            selected = selected.translate(
                request.translate_to
            )

        fetched = selected.fetch()

        return Transcript(
            video=VideoMetadata(
                id=video_id,
                url=request.url,
                platform=VideoPlatform.YOUTUBE,
                title=self._fetch_title(video_id)
            ),
            language=TranscriptLanguage(
                name=fetched.language,
                code=fetched.language_code,
                is_generated=fetched.is_generated,
                is_translatable=selected.is_translatable
            ),
            source=source,
            segments=[
                TranscriptSegment(
                    text=segment.text,
                    start=segment.start,
                    duration=segment.duration
                )
                for segment in fetched
            ]
        )