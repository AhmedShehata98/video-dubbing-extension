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

## Pipeline (resumable)

    POST   /pipeline   {url, source_lang, target_lang, until, voice?, model?, refresh?}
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
