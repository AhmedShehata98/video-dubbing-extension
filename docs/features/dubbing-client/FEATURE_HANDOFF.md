# Feature Handoff: Dubbing client (browser extension)

- Feature ID: not assigned
- Stage: testing
- State: ready-for-handoff
- Updated: 2026-12-21
- Next responsible role: suggested: developer doing manual acceptance in Chrome

## Objective and scope
- Objective: popup and on-page overlay in `client/` for the server's `/pipeline`.
- Design: Stitch project `9332056754847702094`. Popup follows the "Blueprint" screens and
  component sheet; the Stitch design-system document and screens 17b-d still show the old style.
- Out of scope: server changes, except `/pipeline` progress reporting (requested 2026-12-16) and any-source-language
  support (needed by the source picker, 2026-12-21).

## Requirements and acceptance criteria
- [x] Create a job (video of the active tab, language, mode, voice) - real server, YouTube.
- [x] Processing, completed, failed and cancel states - mock. There is no queued state in the API.
- [x] Preview and download (audio-only WAV) - real server.
- [x] API errors shown, with retry - mock.
- [ ] YouTube without English captions: pick a source language - unit tests only, not seen in Chrome.
  Udemy too (2026-12-21): after the token consent, the popup sends the token to list captions.
- [ ] Udemy on a real, signed-in lecture - only a stub page with a fake cookie.
- [ ] Toolbar popup clicked by hand - automation opened `popup.html` as a page.
- [ ] Drift warning (16), autoplay-blocked notice, YouTube ads - not exercised.

## Decisions
| Decision | Status | Source |
| --- | --- | --- |
| Popup and overlay | confirmed | user |
| Download is one WAV built in the client | confirmed | user |
| Udemy token read from the cookie, with a first-use notice | confirmed | user |
| Jobs run in the background worker; audio is held by the content script | proposed | implementation |
| Blueprint style; system dark is Stitch navy, system light is derived from it | confirmed | user, 2026-12-17 |
| Clips are trimmed and queued, never cut; up to 1.3x faster; the voice may run behind | confirmed | user, 2026-12-17 |

## API gaps
1. No queued state, percentage or ETA. Current step: resolved 2026-12-16. The client sends `job_id`
   with `POST /pipeline` and polls `GET /pipeline/progress/{job_id}` (in memory, single process).
2. No dubbed media file.
3. No voice names, gender or language metadata (dubbing assumed Arabic only).
4. No speed option on `/pipeline` (06 slider omitted).
5. No usage or quota endpoint (07, 15 and the minutes footer not built).
6. No speech recognition (13 button omitted); Japanese (01) unsupported.
7. Cancel: resolved 2026-12-16. `/pipeline` aborts the in-flight LLM request on client disconnect
   and stops dubbing before the next segment (`server/app/cancellation.py`).
8. No server authentication.

## Stitch screens and components
| Stitch | Component |
| --- | --- |
| 01 | `OnboardingScreen` (+ Udemy notice) |
| 02 | `HomeScreen` |
| 03, 13 | `StatusScreens` |
| 04 | `ModeScreen` |
| 05, 06 | `SettingsScreen`, `CaptionSettings`, `VoiceList` |
| 08, 09 | `ProcessingScreen` |
| 10, 11, 12, 16 | `ActiveScreen` |
| 14 | `ErrorScreen` |
| 17 | `ReadyScreen`, `DubExport` |
| 18, 19, 21 | `CaptionCard` |
| 20 | `PlayerChip` |
| 22, 23 | `Notices` |

## Deviations from Stitch
- Omissions listed under API gaps; raw voice names (`am6`) instead of Layla/Tariq/Noor.
- "Save for later" replaced by preview, download and "Regenerate".
- Added: Udemy notice and consent screen, "page was reloaded" screen.
- Dubbing chip sits at the top right of the video, not inside the player bar.
- Active screens show video/dubbing time instead of a waveform.
- Themes follow the system; the extension UI is not translated to Arabic.
- Blueprint: the overlay has no Blueprint screen, so it follows the component sheet's caption card
  and stays dark in both themes. No waveform card on the active screen and no voice summary footer
  on 06. Screens 03, 09, 10, 12 and 14 follow their siblings, without reading their HTML.
- Overlay uses a system font. Flag emoji were replaced by native language names.
- Home, mode selection and caption settings show a video-frame preview (not in Stitch).
- The home banner about lowered original audio was removed to fit the 600 px popup.
- Onboarding no longer repeats the mode explanations.
- Screens 10, 12, 19 and 22 were built from the sibling screens and the plan, without reading their HTML.

## Technical context
- `client/src/modules/{dubbing,settings,overlay}`, `client/src/shared`, `client/entrypoints`.
- All requests: `client/src/shared/api/client.ts`. Setup: `client/README.md`.
- Endpoints: `POST /pipeline`, `GET /tts/models?load=true`, `POST /tts`,
  `GET /transcript/youtube/languages`. `DELETE /pipeline` is unused (`refresh: true` instead).
- `client/` is its own git repository; `docs/` belongs to the outer one and is not committed.

## Verification
- `npm run typecheck`, `lint`, `test` (31 tests), `build`: passed on 2026-12-16.
- Playwright Chromium, real server and YouTube: captions + dubbing on a 19 s video.
- Same, mock server: 75 s request with popup closed, cancel, TTS failure and retry, pause,
  navigation, reload, unsupported page, Udemy consent and 401. Scripts were temporary.

## Risks and open questions
- Voice delay on dense speech: simulated worst 38 s in the player and 86 s in the downloaded WAV
  (video `ty8i2zl9q2c`). Next: give the translator the real gap to the next caption.
- At 2x video speed the simulation still loses words in one clip of that video.
- The queueing fix has not been listened to in Chrome.
- A request over about 5 minutes may hit Chrome's service worker limit: not tested.
- No control to withdraw the Udemy consent once given.
- A job result is lost when the video page reloads; translating again reuses the server cache.

## Next steps
1. Load `client/.output/chrome-mv3` and run one YouTube and one Udemy lecture by hand.
2. Try a long (30+ min) video to check request duration and message size.
3. Decide whether to add consent withdrawal in Settings.

## Handoff history
- 2026-12-21 - Added the source language picker (English is still used when present); the server
  accepts any `source_lang`. Typecheck, lint, 61 tests, build passed; server validation checked with a
  fake translator. Not committed, not seen in Chrome, no real non-English video translated.
- 2026-12-17 - Fixed: the overlay ignored settings changes after a video loaded; added a dubbed voice
  volume; voice samples can pause. Added screen, toggle and overlay animations. Typecheck, lint,
  42 tests, build passed; sliders and sample button exercised in Playwright with the mock API. The
  dubbed voice level has not been listened to.
- 2026-12-17 - Blueprint restyle (3 commits in `client/`): typecheck, lint, 41 tests, build passed;
  popup and overlay screenshots in Playwright Chromium, both themes, mock API and stub YouTube page.
  Not seen: real Chrome toolbar popup, real YouTube or Udemy, drift warning, no-transcript screen.
- 2026-12-17 - Fixed clips losing their last words: typecheck, lint, 41 tests, build passed;
  player simulated on the cached dubs.
- 2026-12-16 - Step states (idle, processing, done) on the processing screen: typecheck, lint, 31
  tests, build passed; progress endpoint checked with a fake pipeline. Not yet seen in Chrome.
- 2026-12-16 - UI polish: typecheck, lint, 31 tests, build passed; screens checked in Playwright
  Chromium (light and dark) with the mock API and a stub YouTube page.
- 2026-12-16 - Implemented and verified.
