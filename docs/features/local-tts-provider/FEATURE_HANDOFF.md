# Feature Handoff: Dubbing with a local served TTS model

- Feature ID: not assigned
- Stage: testing
- State: ready-for-handoff
- Updated: 2026-12-17
- Next responsible role: suggested: developer testing by hand with a real local TTS server

## Objective and scope
- Objective: in Settings, Dubbing, the user picks **Built-in** (the server's tiny-voca) or **Local
  server**. Local server takes a URL, a voice ID and an optional model name. Save makes it the
  dubbing model for every job.
- Out of scope: auto-discovery of voices, concurrent synthesis, non-loopback hosts.

## Requirements and acceptance criteria
- [x] Built-in / Local server switch. Built-in takes effect at once; Local only on Save with valid
  fields. Checked in Playwright.
- [x] URL, voice ID and model (default `tts-1`) fields with validation errors. Checked in Playwright.
- [x] Values are kept after the popup reopens. Checked in Playwright.
- [x] Test voice plays a sample through the local server. Checked in Playwright against a stub.
- [x] A dubbing job uses the local server (voice `af_bella` came back). Checked against a stub.
- [ ] Tried with a real local TTS server (for example Kokoro-FastAPI), and the result listened to.

## Decisions
| Decision | Status | Source |
| --- | --- | --- |
| The local server speaks the OpenAI speech API (`POST {base}/v1/audio/speech`, WAV) | confirmed | user, 2026-12-17 |
| The Python server calls it, not the extension; no new extension permission | confirmed | user, 2026-12-17 |
| Optional model-name field, default `tts-1` | confirmed | user, 2026-12-17 |
| `base_url` limited to `localhost` / `127.0.0.1` / `::1`, enforced on server and client | proposed | plan; the server has no auth |
| Local dubs cached under the variant `local:{base_url}:{model}:{voice}` | proposed | implementation |

## Technical context
- Plan: `C:\Users\midoe\.claude\plans\plan-to-the-new-lexical-matsumoto-of-59d8b7a0-acc2-49d8-b628-957d598b7648.md`
- Server (outer repo, commit `4d1ea5a`):
  - `server/app/modules/tts/engines/openai_compatible.py`: the engine.
  - `local_engine` in `engines/__init__.py`.
  - `LocalTTSProvider` in `tts/schemas.py`.
  - `provider` on `POST /tts`, and `tts_provider` on `POST /pipeline` (`pipeline/service.py`
    `_engine`, `_tts_variant`).
  - `server/README.md`.
- Client (`client/` repo, commit `4ea8543`):
  - `src/modules/settings/components/LocalTtsForm.tsx`.
  - `hooks/useLocalTtsTest.ts`.
  - `services/localTts.ts` (validation, with tests).
  - `ttsSource` and `localTts` in `services/store.ts`.
  - `TextField` in `src/shared/ui/controls.tsx`.
  - `buildRequest` in `src/modules/dubbing/services/jobs.ts`.
- Errors from the local server come back as 502 `tts_failed`, with the server's message. The error
  screen adds a hint to check the local server.

## Verification
- Server, 2026-12-17: `TestClient` (with `server/.venv`) against a stub OpenAI-compatible server on
  port 8880. Results:
  - `/tts` with `provider`: 200, and stereo 22.05 kHz audio came back as mono.
  - Bad voice: 502. Server down: 502 "Could not reach…".
  - Non-loopback host and `ftp://`: 422.
  - `/pipeline` dub: the tts step ran, then came from the cache under the `local:` variant.
  - Unknown built-in model: still 404.
  - Built-in tiny-voca `/tts`: still 200.
- Client, 2026-12-17: typecheck, lint, 51 tests and build passed. The Playwright checks used
  headless Chromium with the unpacked build, the user's running API server and the stub TTS. Each
  case passed:
  - switch;
  - errors;
  - save, with "Saved" shown;
  - reopen;
  - test voice;
  - dubbing job;
  - back to built-in.
  The stub's cache row was deleted afterwards.
- Not checked: the real Chrome toolbar popup, a real TTS model, and hearing the audio.

## Risks and open questions
- Dubbing text is diacritized Arabic. Many local models (for example Kokoro) have no Arabic voice.
- There is one HTTP request per segment, sent one after another. Long videos may be slow, and the
  read timeout is 120 s per segment.
- Users on another machine of their LAN are refused, because of the loopback rule.
- Saving a new URL or voice does not invalidate earlier local dubs. They are kept under their own
  variant.
- 2026-12-17, manual test: a dub with Local server selected came back from tiny-voca. The cache
  row (13:08 UTC) is `tiny-voca-arabic-v2.1:pm2`, so the request had no `tts_provider`. The build
  (11:10 UTC) has it, and the code path is correct. Likely cause: the unpacked extension was not
  reloaded, so the popup was new but the background worker still ran the old `buildRequest`.
  After every `pnpm build`, reload the extension in `chrome://extensions`.

## Next steps
1. Run a real OpenAI-compatible TTS server that has an Arabic voice, then dub one YouTube video in
   Chrome and listen to it.
2. Confirm or relax the loopback-only rule.
3. If long videos are slow, consider concurrent segment requests.

## Handoff history
- 2026-12-17: Planned, implemented and verified against a stub server (see Verification).
