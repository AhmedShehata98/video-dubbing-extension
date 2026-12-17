# Feature Handoff: Resumable dubbing pipeline with step cache

- Feature ID: not assigned
- Stage: testing
- State: ready-for-handoff
- Updated: 2026-12-16
- Next responsible role: suggested: client/extension engineer (consume `/pipeline`)

## Objective and scope
- Objective: run transcript -> translation -> (dubbing) for a video, and resume from the failed step on retry.
- In scope: `POST /pipeline`, `DELETE /pipeline`, SQLite cache keyed by platform, video id, source and target language.
- Out of scope: client changes, caching inside `/transcript`, `/translate` and `/tts`, per-segment or per-batch resume, cache expiry.

## Requirements and acceptance criteria
- [x] Translate only (`until: "translate"`) and translate then dub (`until: "dub"`) - verified with fakes.
- [x] A retry resumes at the failed step - verified for translation and TTS failures.
- [x] Changing voice reruns only TTS; `refresh` and `DELETE` discard saved steps - verified.
- [ ] Real run with YouTube, the LLM and the TTS model through uvicorn - not done.
- [ ] Udemy transcript fetch through `/pipeline` with a real token - not done (only the 401 without a token).

## Decisions and constraints
| Decision | Status | Source / rationale |
| --- | --- | --- |
| New pipeline endpoint; existing endpoints unchanged | confirmed | user answer |
| SQLite storage | confirmed | user answer |
| TTS cache variant is `model:voice` as sent (`am6` and its numeric id cache separately) | proposed | implementation; avoids loading the model on cache hits |
| A translation with a different segment count is rejected, not cached | proposed | implementation |
| Cached Udemy steps are served without a token | confirmed | approved plan |

## Technical context
- Module: `server/app/modules/pipeline/` (`cache.py`, `models.py`, `service.py`, `routes.py`), wired in `server/app/main.py`.
- Added `video_id()` and `platform` to both transcript providers, and `TranscriptService.resolve_video()`.
- DB: `server/cache/pipeline.sqlite3` (gitignored), override with `PIPELINE_CACHE_DB`.
- Languages are request codes (`en`, `ar`); `translation` in the response holds names (`English`, `Arabic`).
- Usage: `server/README.md`.

## Verification
- A scripted FastAPI `TestClient` run with fake fetch, translate and TTS passed (resume, cache hits, 450 segments in 3 TTS batches, 400/401/404/422, delete). The script lived in a temporary scratchpad and is not in the repo.

## Risks and open questions
- A TTS failure reruns all segments of the TTS step.
- Responses and cache rows carry base64 audio and can be large; the cache never expires.
- The server has no authentication and allows any origin, so anyone who can reach it can read cached Udemy transcripts. Revisit before exposing it beyond localhost.
- The per-key lock works within one process only.
- Dubbed clips can be longer than their slots (see `docs/features/local-tts-api/FEATURE_HANDOFF.md`).

## Next steps
1. Run one real video through uvicorn, both modes.
2. Add the offline check as a test in the repo.
3. Call `/pipeline` from the extension.

## Handoff history
- 2026-12-16 - Implemented and verified offline.
