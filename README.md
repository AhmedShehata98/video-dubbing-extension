# Video Dubbing Extension

Translated captions and Arabic AI dubbing for YouTube videos and Udemy lectures: a browser
extension backed by a local FastAPI server.

## How it works

1. **Transcript**: fetch the video's captions from YouTube or Udemy.
2. **Translate**: an LLM reads the video context, writes the dialogue batch by batch and,
   for Arabic, adds diacritics (LangGraph).
3. **Dub**: synthesize one audio clip per segment with a local TTS model.

The pipeline saves each successful step per video and language pair, so a failed job
resumes where it stopped.

![Translation graph](server/translation_graph.png)

## Repository layout

| Path | Contents |
| --- | --- |
| `server/` | FastAPI API: transcripts, translation, TTS and the resumable pipeline |
| `docs/features/` | Design notes and handoffs per feature |
| `client/` | Browser extension (WXT, React), in its own repository: [video-dubbing-extension-client](https://github.com/AhmedShehata98/video-dubbing-extension-client). Clone it into `client/` |

## Run the server

Run these from `server/`, in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env   # then fill in the LLM settings
uvicorn app.main:app --reload
```

`GET http://localhost:8000/health` returns `{"status": "ok"}`, and the API docs are at
`http://localhost:8000/docs`.

See [server/README.md](server/README.md) for the endpoints, the TTS models and the pipeline.

## Text-to-speech options

- `tiny-voca-arabic-v2.1`: the default, small and runs on CPU.
- `habibi-tts` (optional): better quality, needs an NVIDIA GPU. Its weights are
  CC-BY-NC-SA-4.0, for **non-commercial use only**.
- Any TTS server on this machine that speaks the OpenAI speech API.

## Security

The server has no authentication and accepts requests from any origin. Run it on your own
machine only and do not expose it to a network. Udemy transcripts need your Udemy access
token, which the extension sends to the server with that request.
