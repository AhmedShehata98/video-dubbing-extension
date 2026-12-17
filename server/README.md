# Server

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    uvicorn app.main:app --reload


## Text-to-speech (local models)

    POST /tts          {model, voice, segments:[{id,text,start,end,speed?}]}
    GET  /tts/models   (?load=true loads models and lists voices)

Returns one base64 WAV per segment with its real `duration`.

Env vars (optional): `TTS_MODELS_DIR` (default `server/models`),
`TTS_DEFAULT_MODEL` (default `tiny-voca-arabic-v2.1`).
The first request downloads the model from Hugging Face.

    curl -X POST localhost:8000/tts -H "content-type: application/json" \
      -d '{"model":"tiny-voca-arabic-v2.1","voice":"am6","segments":[{"id":0,"text":"مَرْحَبًا.","start":0,"end":2}]}'

Add a model: implement `TTSEngine` in `app/modules/tts/engines/` and register
it in `engines/__init__.py`. Arabic text must already be diacritized (the CATT
diacritizer is bypassed).

### A TTS server on this machine

Instead of a built-in model, `/tts` (`provider`) and `/pipeline`
(`tts_provider`) can use any server that speaks the OpenAI speech API
(`POST {base_url}/v1/audio/speech`, WAV output), such as Kokoro-FastAPI or
LocalAI. `voice` is passed through as is; `model` defaults to `tts-1`.

    "tts_provider": {"base_url": "http://localhost:8880", "model": "kokoro"}

`base_url` must be `localhost`, `127.0.0.1` or `::1`: this server has no
authentication and must not fetch other hosts. The dubbing text is Arabic
with tashkeel, so the local model needs an Arabic voice. Errors from that
server come back as `502 tts_failed`.

## Pipeline (resumable)

    POST   /pipeline   {url, source_lang, target_lang, until, voice?, model?, tts_provider?, refresh?}
    DELETE /pipeline?url=&source_lang=&target_lang=

`until` is `translate` (fetch transcript, translate) or `dub` (also
synthesize; needs `voice`). Each successful step is saved per video and
language pair, so sending the same request again after a failure resumes at
the failed step. `refresh: true` discards the saved steps first. Udemy also
needs the `X-Udemy-Access-Token` header to fetch a transcript.

The cache is `server/cache/pipeline.sqlite3` (override with
`PIPELINE_CACHE_DB`).

    curl -X POST localhost:8000/pipeline -H "content-type: application/json" \
      -d '{"url":"https://youtu.be/dQw4w9WgXcQ","source_lang":"en","target_lang":"ar","until":"dub","voice":"am6"}'
