# Server

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    uvicorn app.main:app --reload


## Text-to-speech (local models)

    POST /tts          {model, voice, segments:[{id,text,start,end,speed?}]}
    GET  /tts/models                    built-in models, their state and voices
    POST /tts/models/{name}/download    download in the background

Returns one base64 WAV per segment with its real `duration`.

Env vars (optional): `TTS_MODELS_DIR` (default `server/models`),
`TTS_DEFAULT_MODEL` (default `tiny-voca-arabic-v2.1`).
Built-in models: `tiny-voca-arabic-v2.1` (21 MB, CPU; downloaded by the first
request that needs it) and `habibi-tts` (see below). A model's `status` is
`not_downloaded`, `downloading` (with `progress`), `ready`, `loaded`, `error`
or `unavailable`. Dubbing with a model that must be downloaded first answers
`409 model_not_ready`.

    curl -X POST localhost:8000/tts -H "content-type: application/json" \
      -d '{"model":"tiny-voca-arabic-v2.1","voice":"am6","segments":[{"id":0,"text":"مَرْحَبًا.","start":0,"end":2}]}'

### Habibi-TTS (optional)

[Habibi-TTS](https://github.com/SWivid/Habibi-TTS) sounds better than
tiny-voca but needs an NVIDIA GPU (about 2 GB of VRAM; about 5 s per 4 s
segment on an RTX 3050) and a 1.4 GB download. Its weights are
CC-BY-NC-SA-4.0: **non-commercial use only**.

    pip install torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu128
    pip install -r requirements-habibi.txt

Without these packages or a GPU the server still runs and reports the model
as `unavailable`. `HABIBI_NFE_STEP` (default 32) trades quality for speed;
16 is about twice as fast.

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

`source_lang` is any caption language code of the video (default `en`); `target_lang` must be a supported language.

`until` is `translate` (fetch transcript, translate) or `dub` (also
synthesize; needs `voice`). Each successful step is saved per video and
language pair, so sending the same request again after a failure resumes at
the failed step. `refresh: true` discards the saved steps first. Udemy also
needs the `X-Udemy-Access-Token` header to fetch a transcript.

Before writing, translation reads the video title and the first 8 segments to
get the subject, category and terms to keep in the source language. Saved
translations are not redone without `refresh: true`.

The cache is `server/cache/pipeline.sqlite3` (override with
`PIPELINE_CACHE_DB`).

    curl -X POST localhost:8000/pipeline -H "content-type: application/json" \
      -d '{"url":"https://youtu.be/dQw4w9WgXcQ","source_lang":"en","target_lang":"ar","until":"dub","voice":"am6"}'
