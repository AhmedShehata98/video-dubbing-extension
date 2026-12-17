# Feature Handoff: Model-agnostic local TTS API

- Feature ID: not assigned
- Stage: testing
- State: ready-for-handoff
- Updated: 2026-12-15
- Next responsible role: suggested: client/extension engineer (consume `/tts`)

## Objective and scope
- Objective: `POST /tts` takes segments, a local model name and a voice, and returns synthesized audio per segment.
- In scope: engine abstraction, registry, tiny-voca engine (`oddadmix/tiny-voca-arabic-v2.1`), route, schemas, README.
- Out of scope: GPU support, CATT diacritization, stitching a single track, extension-side playback.

## Requirements and acceptance criteria
- [x] Endpoint accepts `{model, voice, segments}` - verified via TestClient.
- [x] Runs tiny-voca-arabic-v2.1 locally (ONNX, CPU) - verified, 24 kHz output.
- [x] Voice accepted by name or id; unknown model 404, bad voice 400, empty text 422.
- [x] Segments over the 512-token limit are split and joined (a 64 s segment synthesized).
- [ ] Listening check of output quality - not done (WAVs were written to the scratchpad, not auditioned).
- [ ] Test through a running uvicorn server and the extension - not done.

## Decisions and constraints
| Decision | Status | Source / rationale |
| --- | --- | --- |
| Response is JSON with a base64 WAV per segment | confirmed | user answer |
| Skip CATT diacritizer; input must be pre-diacritized (`af.diacritize` patched to identity) | confirmed | user answer; avoids torch |
| Voice is request-level, not per segment | proposed | plan; draft had per-segment voice |
| Segment uses `start`/`end` (kept from draft), unlike `/translate` which returns `start`/`duration` | resolved 2026-12-15: `/tts` accepts `end` or `duration`; `id` is optional (defaults to index) | confirmed | user's real request used `/translate` shape |

## Technical context and dependencies
- `server/app/modules/tts/engines/` (`base.py`, `tiny_voca.py`, `__init__.py` registry), `schemas.py`, `service.py`, `routes.py`; wired in `server/app/main.py`.
- Model downloaded on first use into `server/models/` (gitignored). Upstream `code/` is loaded as package `tiny_voca_ar` from the snapshot.
- `server/requirements.txt` rewritten to include the previously missing deps. The new entries were derived from imports, not from a clean install.
- Old `tts/model.py` deleted (it imported a package that does not exist).

## Progress and verification
- Completed: all of the above.
- Verification: scripted TestClient run (default Python venv `.venv`): `/tts/models`, a 3-segment POST (200; durations 2.98 s, 2.08 s, 64.05 s), 404/400/422 cases, `catt_tashkeel` never imported.
- Remaining: items unchecked above.

## Risks, blockers and open questions
- Undiacritized text may be mispronounced; consider making the translation prompt fully diacritize Arabic.
- Pin an HF `revision` for reproducibility (not done; follows latest main).
- The first request blocks on the model download.
- Synchronous synthesis of 200 segments may be slow; no timing was measured.

- Observed 2026-12-15: on a real 13-segment request (voice sm3), every clip was longer than its slot (audio 1.1x-5.3x the slot length, e.g. 4.36 s vs 1.67 s). Timing fit is unsolved; `speed` is capped at 1.6 and is not auto-fitted.

## Next steps
1. Start uvicorn and audition the generated WAVs.
2. Map `/translate` output (`start`, `duration`) to `/tts` input (`end = start + duration`) in the client.
3. Pin the model revision; add unit tests.

## Canonical references
- Plan: `C:\Users\midoe\.claude\plans\implement-tts-model-with-frolicking-gray-of-7f091a30-09bb-4bbe-9b6a-fc013b19acdd.md`
- Model: https://huggingface.co/oddadmix/tiny-voca-arabic-v2.1
- Usage: `server/README.md`

## Handoff history
- 2026-12-15 - Implemented and verified against tiny-voca-arabic-v2.1.
