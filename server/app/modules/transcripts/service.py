import requests
from .providers.udemy import UdemyProvider
from .providers.youtube import YouTubeProvider
from pprint import pprint

from .models import (
    Transcript,
    TranscriptRequest,
    TranscriptLanguage,
    VideoPlatform,
)


class TranscriptService:

    def __init__(
        self,
        providers: list[
         UdemyProvider,
         YouTubeProvider
        ]
    ):
        self.providers = providers

    def _resolve_provider(
        self,
        url: str
    ) -> YouTubeProvider | UdemyProvider:

        for provider in self.providers:
            if provider.supports(url):
                return provider

        raise ValueError(
            f"Unsupported platform: {url}"
        )

    def resolve_video(self, url: str) -> tuple[VideoPlatform, str]:
        """Identify the video from its URL, without any network call."""

        provider = self._resolve_provider(url)

        return provider.platform, provider.video_id(url)

    def fetch(
        self,
        request: TranscriptRequest
    ) -> Transcript:

        provider = self._resolve_provider(
            request.url
        )

        return provider.fetch(request)

    def get_languages(
        self,
        url: str
    ) -> list[TranscriptLanguage]:

        provider = self._resolve_provider(url)

        return provider.get_languages(url)


if __name__ == "__main__": 
    
   transcriptService = TranscriptService(providers=[UdemyProvider(requests.Session()), YouTubeProvider()])
   data = transcriptService.fetch(
      TranscriptRequest(
        url="https://www.udemy.com/course/langchain/learn/lecture/51122525",
        languages=["en"]
      )
   )
   pprint(data)
   