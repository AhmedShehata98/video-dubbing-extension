import re
from urllib.parse import urlparse, parse_qs


def extract_youtube_video_id(url: str) -> str | None:
    try:
        parsed = urlparse(url)
        host = re.sub(r"^(www\.|m\.)", "", parsed.hostname or "")
        path = parsed.path.strip("/").split("/")
        video_id = None

        if parsed.scheme not in ("http", "https"):
            return None

        if host == "youtu.be":
            video_id = path[0]

        elif host in ("youtube.com", "youtube-nocookie.com"):
            if parsed.path == "/watch":
                video_id = parse_qs(parsed.query).get("v", [None])[0]

            elif len(path) >= 2 and path[0] in (
                "embed", "shorts", "live", "v"
            ):
                video_id = path[1]

        if video_id and re.fullmatch(r"[a-zA-Z0-9_-]{11}", video_id):
            return video_id

        return None

    except ValueError:
        return None