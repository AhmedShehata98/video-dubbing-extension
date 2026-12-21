# Feature Handoff: Choice of built-in TTS models (tiny-voca + Habibi-TTS)

- Feature ID: not assigned
- Stage: testing
- State: ready-for-handoff (implemented; hand testing and two listening checks open)
- Updated: 2026-12-17
- Next responsible role: suggested: user, to install the Habibi packages and test in Chrome

## Objective and scope
- Objective: the server offers more than one built-in TTS model. Habibi-TTS
  (<https://github.com/SWivid/Habibi-TTS>) is added next to tiny-voca. On first use the popup asks
  which built-in models to download (tiny, Habibi, or both; tiny is preselected). Settings, Dubbing,
  Built-in gets a model selector with per-model download state and the voice list of that model.
- In scope:
  - Server: a Habibi engine, a model registry that reports download state without loading every
    model, a background download endpoint with progress, `model` honoured end to end.
  - Client: an onboarding step for model choice, a model selector in Settings, the chosen model sent
    with every dub job and voice sample.
- Out of scope: custom reference voices (user-uploaded voice cloning), Habibi Specialized dialect
  checkpoints beyond the one chosen below, deleting downloaded models, GPU setup automation,
  installing Python packages from the extension.

## What Habibi-TTS is (findings, 2026-12-17)
- Fine-tune of F5-TTS. `pip install habibi-tts` (0.1.3), depends on `f5-tts>=1.2.0` and
  `torch>=2.4.0,<2.9.0`. The server venv has Python 3.12 and no torch today.
- Weights on HF `SWivid/Habibi-TTS` (10.8 GB repo in total):
  - `Unified/model_200000.safetensors` + `vocab.txt`: one model, all dialects, takes a dialect id.
  - `Specialized/{MSA,SAU,UAE,ALG,IRQ,EGY,MAR}/model_*.safetensors`: one per dialect.
  - Vocoder: Vocos `charactr/vocos-mel-24khz`, loaded separately.
  - Measured download: `Unified/model_200000.safetensors` 1,348.8 MB + Vocos `pytorch_model.bin`
    54.4 MB, so about **1.40 GB** in total. (Tiny-voca's size still to be read the same way.)
- Zero-shot voice cloning: every call needs a reference clip **and its exact transcript**. The
  package ships references in `habibi_tts/assets/` (MSA, Najdi, Hijazi, Gulf, UAE, ALG, IRQ, EGY,
  MAR) with transcripts in `assets/README.md`. These become the model's "voices".
- No public synthesis function: the CLI module parses `sys.argv` at import. The engine must call
  `f5_tts.infer.utils_infer.load_model` / `load_vocoder` and `habibi_tts.infer.utils_infer.
  infer_process(ref_audio, ref_text, gen_text, model, vocoder, ..., speed, fix_duration, dialect_id)`
  directly. Output is 24 kHz.
- The dialect id is only a marker character wrapped around the text (`①〈text〉` for MSA), so any
  reference voice can be paired with any dialect id.
- Speed: flow matching with `nfe_step=32` by default. See the spike results below.
- Licence: code MIT. Weights: **Unified, SAU, UAE are CC-BY-NC-SA-4.0 (non-commercial)**;
  MSA, EGY, IRQ, ALG, MAR are Apache-2.0.

## Spike results (2026-12-17, this machine)
- Setup: scratch venv `S:\Projects\ai-enginner-lab\habibi-spike\.venv` (outside the repo), Python
  3.12, `torch==2.8.0+cu128`, `torchaudio==2.8.0`, `habibi-tts` 0.1.3; weights in
  `habibi-spike\models`. Script `habibi-spike\spike.py`; test text = six real segments of video
  `51288657` from the pipeline cache (fully diacritized by the translation step, 4 s slots).
  Output WAVs in `habibi-spike\out\{cuda,cpu}\`.
- Hardware: RTX 3050 6 GB Laptop GPU (driver 581.86), i5-13450HX, 24 GB RAM.
- Load (from local files): 2.7-4.2 s; 705 MB VRAM after load, **1.94 GB peak** while synthesizing.
- GPU, per 4 s segment: **~4.5-5.5 s at nfe 32**, **~2.2-3.1 s at nfe 16**. First call ~6.5 s
  (warm-up). A 23-segment video ≈ 1-2 min; a 150-segment lecture ≈ 6-13 min.
- CPU, nfe 16: **~42-54 s per segment** (first call 107 s). A 150-segment lecture ≈ 2 hours, so
  CPU is not usable in practice.
- **Diacritics change the length, not just pronunciation.** Habibi estimates output length from the
  UTF-8 byte count of the text, and each haraka adds 2 bytes. Diacritized segments came out
  ~1.7x longer (e.g. 6.42 s vs 3.75 s for the same 4 s segment), i.e. slow speech that overruns
  the slot. Passing `fix_duration` = ref length + length estimated from the *undiacritized* text
  keeps the tashkeel and gives the same length as plain text (3.78 s vs 3.75 s). Pronunciation of
  the three variants still needs a listen (`msa_nfe32_diac_*`, `_plain_*`, `_diacfix_*`).
- The dialect id does not change length. All nine voices with their own id vs the MSA id are in
  `out\cuda\voice_*_{owndialect,msadialect}.wav` for a listening comparison.
- Integration gotchas found:
  - `infer_process` `print()`s the Arabic text; on a cp1252 Windows console this raises
    `UnicodeEncodeError`. The engine must silence/redirect stdout around the call (or the server
    must run with `PYTHONUTF8=1`).
  - `preprocess_ref_audio_text` needs pydub + ffmpeg for the `.mp3` references and writes temp
    files. Not needed: `soundfile` reads all nine clips (all 5.5-9.2 s, under the 12 s limit), so
    the engine converts them once to 24 kHz mono WAV under the model dir.
  - `load_vocoder(is_local=True, local_path=...)` and `load_model(ckpt, vocab_file=...)` work fully
    offline (`HF_HUB_OFFLINE=1`) from the downloaded files.
  - `infer_process` uses a `ThreadPoolExecutor` per call; the engine lock still serializes calls.

## Requirements and acceptance criteria
- [ ] Fresh install: onboarding shows a "Dubbing models" step with Tiny (checked) and Habibi
  (unchecked), each with download size, speed note and licence. At least one must stay checked.
- [ ] "Get started" asks the server to download every checked model and sets the active built-in
  model to tiny if checked, else Habibi. Downloads continue if the popup closes.
- [ ] If the server is unreachable during onboarding, the user can still finish; Settings shows the
  models as "Not downloaded" with a Download button.
- [ ] If Habibi's Python packages are missing on the server, onboarding and Settings show it as
  unavailable with the install hint, and it cannot be checked.
- [ ] Settings, Dubbing, Built-in: a model list showing Ready / Downloading NN% / Not downloaded /
  Unavailable / Error, with Download and Retry. Selecting a Ready model makes it active at once.
- [ ] The voice list shows the active model's voices; samples play through that model.
- [ ] Voice choice is remembered per model; switching models does not send a voice the other model
  lacks.
- [ ] A dub job uses the active model and voice. A cached tiny dub is not returned for a Habibi job
  (the cache variant already includes the model name).
- [ ] Starting a dub with a model that is not downloaded fails fast with `model_not_ready`, and the
  error screen links to Settings, instead of downloading a GB inside the pipeline request.
- [ ] Existing users (already onboarded) keep tiny with their saved voice and do not see onboarding
  again.
- [ ] `GET /tts/models` no longer loads or downloads models as a side effect.

## Implementation status (2026-12-17)
Server (outer repo, **not committed**): `engines/base.py`, `engines/habibi.py` (new),
`engines/__init__.py`, `engines/tiny_voca.py`, `tts/routes.py`, `tts/schemas.py`,
`pipeline/service.py`, `pipeline/routes.py`, `requirements-habibi.txt`, `server/README.md`.
Client (`client/` repo, committed): model choice in onboarding (`ModelChoice.tsx`), model list in
Settings (`BuiltinModels.tsx`, `useTtsModels.ts`), per-model voice, `builtinModel` sent with jobs,
`model_not_ready` / `model_unavailable` error copy, mock API.

Where the code differs from the technical plan below:
- Tiny keeps downloading itself on first use (`auto_download`, 21 MB). Only Habibi answers
  `model_not_ready`.
- Habibi calls `infer_batch_process` per text chunk (a fixed duration applies to one batch),
  with reference clips held in memory. No stdout redirect and no warm-up run.
- Every Habibi voice uses the MSA dialect id (default for open question 5).
- `GET /tts/models` dropped `load`. Tiny's voice names are listed before it is downloaded.

Verification, 2026-12-17:
- Server venv (no torch), `TestClient`: Habibi `unavailable`, 409 `model_unavailable` on `/tts`,
  download and `/pipeline`; unknown model 404; tiny downloaded into an empty folder with progress
  and synthesized.
- Spike venv + server requirements, real GPU: Habibi `model_not_ready` when absent; all nine
  voices, speed 1.3, long multi-chunk, one-word and punctuation-only text returned audio. A 4 s
  segment came out 3.4 s long. First request (imports and load) took 43 s, later ones about 4 s.
- Client: typecheck, lint, 57 tests, build. Playwright Chromium against the mock API: onboarding
  choices, hidden for Spanish, download progress, model and voice switching, unavailable Habibi,
  old `voice` setting migrated; no page errors.
- Not run: a dub job from a real video page, the `model_not_ready` error screen, a real Habibi
  download through the server, and listening to any audio.

## Decisions and constraints
| Decision | Status | Source / rationale |
| --- | --- | --- |
| Habibi runs in the API server as a built-in engine, like tiny-voca | confirmed | user, 2026-12-17 |
| Onboarding asks tiny / Habibi / both, default tiny | confirmed | user, 2026-12-17 |
| Settings gets a built-in model selector | confirmed | user, 2026-12-17 |
| Habibi deps go in an optional `server/requirements-habibi.txt`; the server starts without them and reports Habibi as unavailable | proposed | torch + f5-tts are large and need a CUDA-specific index URL on Windows |
| Habibi "voices" = the bundled reference clips, each mapped to its dialect id | proposed | needs reference audio + transcript per call |
| Downloads happen in a server background thread; the client polls `GET /tts/models` | proposed | a 1+ GB download cannot live inside one HTTP request or the MV3 popup |
| Weights go under `TTS_MODELS_DIR` (`server/models/<name>`), vocoder included, loaded with `is_local=True` | proposed | same place as tiny-voca; no stray HF cache |
| Ship the Habibi **Unified** checkpoint (all nine voices, dialect id per voice); CC-BY-NC-SA-4.0 is acceptable | confirmed | user, 2026-12-17: the extension and model will not be used commercially |
| Habibi keeps the tashkeel from the translation step but sizes each clip with `fix_duration` computed from the undiacritized text | proposed | spike: diacritized text otherwise runs ~1.7x long; final pick after listening |
| Habibi needs a CUDA GPU: without one it is reported `unavailable` ("needs an NVIDIA GPU") | proposed | spike: ~50 s per segment on CPU |
| Default `nfe_step` 32 (quality), env `HABIBI_NFE_STEP` to lower it | proposed | spike: 32 ≈ 5 s, 16 ≈ 2.5 s per segment on an RTX 3050 |
| Skip the onboarding model step when the learning language is not Arabic; tiny downloads the first time Arabic dubbing is chosen | proposed (adopted as default) | assistant suggestion, 2026-12-17; user said "go ahead" without objecting |

## Technical plan

### Server (`server/app/modules/tts/`)
1. `engines/base.py`
   - Add `ModelSpec` metadata on each registry entry: `label`, `size_bytes` (approx.),
     `license`, `languages`, `needs` (python modules to import).
   - Add to `TTSEngine`: `download()` (fetch weights only) and `is_downloaded()` (files present),
     split out of `load()`. `load()` calls `download()` first, so tiny keeps working.
2. `engines/habibi.py` (new) `HabibiEngine`:
   - `download()`: `snapshot_download("SWivid/Habibi-TTS", allow_patterns=["<checkpoint>/*"],
     local_dir=models_dir()/"habibi-tts")` and `snapshot_download("charactr/vocos-mel-24khz",
     local_dir=models_dir()/"vocos-mel-24khz")`.
   - `load()`: import lazily (`torch`, `f5_tts`, `habibi_tts`), require CUDA, build the model from
     `F5TTS_v1_Base.yaml` as the CLI does, load the vocoder with `is_local=True`, and convert each
     bundled reference once to 24 kHz mono WAV with `soundfile` (not `preprocess_ref_audio_text`:
     it needs ffmpeg and writes temp files). Run one warm-up synthesis.
   - `voices`: `[VoiceInfo(i, name)]` for MSA, Najdi, Hijazi, Gulf, UAE, ALG, IRQ, EGY, MAR with
     their transcripts (copied into the engine from `assets/README.md`); known without loading, so
     the voice list shows before download.
   - `synthesize(text, voice_id, speed)`: `infer_process(...)` with the voice's ref clip, transcript
     and dialect id, under `self.lock`, with `show_info`/`progress` off and stdout redirected (the
     function prints Arabic and crashes on a cp1252 console). `fix_duration` = ref length + length
     estimated from the text without harakat, divided by `speed`. Returns float32 mono at 24 kHz,
     peak-normalised as tiny does.
   - `nfe_step` from env `HABIBI_NFE_STEP` (default 32).
   - Status `unavailable` with a reason when the packages are missing or `torch.cuda.is_available()`
     is false.
3. `engines/__init__.py`
   - Register `"habibi-tts"` next to `"tiny-voca-arabic-v2.1"`.
   - New download manager: `start_download(name)` runs `engine.download()` in a thread and stores
     state `{status: idle|downloading|ready|error, downloaded_bytes, total_bytes, error}`. Progress =
     bytes on disk under the model dir (including `.incomplete` files) over `total_bytes` from
     `HfApi().model_info(files_metadata=True)` filtered by the allow patterns.
   - `model_status(name)`: `unavailable` (missing modules), `not_downloaded`, `downloading`,
     `ready` (on disk), `loaded`, `error`.
   - `get_engine(name)` raises `ModelNotReadyError` if the files are not on disk, instead of
     downloading inside a request.
4. `schemas.py` `ModelInfo`: add `label`, `status`, `progress` (0..1 or null), `size_bytes`,
   `license`, `device` (once loaded), `error`, `unavailable_reason`. Keep `name`, `loaded`,
   `sample_rate`, `voices` for compatibility.
5. `routes.py`
   - `GET /tts/models`: status of every model, no side effects. Drop `load=true` (or keep it as a
     no-op for one release).
   - `POST /tts/models/{name}/download`: 202, idempotent; 404 unknown, 409 `model_unavailable`.
   - `POST /tts`: map `ModelNotReadyError` to 409 `model_not_ready`.
6. `pipeline/service.py`: the request's `model` already flows through `_engine` and `_tts_variant`;
   check readiness up front next to the existing unknown-model check and map to `model_not_ready`
   in `pipeline/routes.py`.
7. `server/requirements-habibi.txt` (`habibi-tts`, `torch==2.8.0`, `torchaudio==2.8.0`) and a README
   section: install from the CUDA index
   (`pip install torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu128`,
   then `pip install -r requirements-habibi.txt`), NVIDIA GPU required, the licence note.

### Client (`client/src/`)
1. `shared/api/types.ts` + `client.ts`
   - `TtsModel` gets the new fields. `fetchTtsModels()` drops `?load=true`.
   - New `downloadTtsModel(name)`.
   - `model_not_ready` and `model_unavailable` copy in `shared/lib/errorCopy.ts`.
2. `modules/settings/services/store.ts`
   - Add `builtinModel: string` (default `'tiny-voca-arabic-v2.1'`) and
     `builtinVoices: Record<string, string>`.
   - Migration in `getSettings()`: a stored `voice` becomes `builtinVoices['tiny-voca-arabic-v2.1']`.
   - Keep the `TtsSource` switch (built-in / local) as is.
3. `modules/settings/hooks/useTtsModels.ts` (new): fetch `/tts/models`, poll every 1.5 s while any
   model is `downloading`, expose `download(name)`.
4. `modules/settings/components/BuiltinModelList.tsx` (new): one row per model with label, size,
   status badge and progress bar, Download / Retry. Selecting a ready row sets `builtinModel`.
   Reuse the radio-row styling of `VoiceList`.
5. `useVoices` / `VoiceList`: take `model` as a prop and use that model's voices from
   `useTtsModels` instead of `[model] = fetchTtsModels()`. While the model is not ready, show
   "Download the model to choose a voice".
6. `SettingsScreen.tsx`, built-in branch: `BuiltinModelList` above the voice list; the voice label
   follows the active model.
7. `dubbing/components/OnboardingScreen.tsx`: add a "Dubbing models" fieldset with two checkable
   cards (tiny preselected; Habibi shows "1.4 GB", "needs an NVIDIA GPU", "higher quality, slower"
   and its licence; disabled with the server's reason when `unavailable`). "Get started" saves
   `builtinModel` and `isOnboarded`, then fires `downloadTtsModel` for each checked model without
   blocking on the result. Shown only when the learning language is Arabic; otherwise nothing is
   downloaded and tiny downloads the first time Arabic dubbing is chosen.
8. `dubbing/services/jobs.ts` `buildRequest` / `resolveVoice`: send
   `model: settings.builtinModel` and the voice from `builtinVoices[model]`, falling back to that
   model's first voice.
9. `scripts/mock-api.mjs`: mock the new model fields, the download endpoint and progress.

### Verification plan
- Server: `TestClient` checks for the status list, download (stubbed `snapshot_download`),
  `model_not_ready` on `/tts` and `/pipeline`, Habibi `unavailable` without torch, and the tiny
  path unchanged.
- Real Habibi run on this machine: one sample per voice, a short dub, and timing on CPU and (if
  present) GPU, recorded here.
- Client: vitest for the settings migration and the per-model voice fallback; Playwright on the
  popup with the mock API for onboarding choices, download progress and model switching.

## Risks, blockers and open questions
1. ~~Which Habibi weights?~~ Resolved: Unified (non-commercial use only, per the user). The
   onboarding and Settings copy still show the CC-BY-NC-SA-4.0 licence, since the weights carry it.
2. ~~Speed on CPU.~~ Measured: ~50 s per segment, unusable. Habibi is GPU-only (proposed).
3. **Diacritics: needs a listen.** Length is solved with `fix_duration`. Still open: does Habibi
   pronounce better with the tashkeel (`out\cuda\msa_nfe32_diacfix_*`) or without
   (`msa_nfe32_plain_*`)? If without, strip harakat inside `HabibiEngine.synthesize`; the cached
   translation stays shared either way.
4. ~~Non-Arabic learners.~~ Default adopted: skip the model step for them.
5. **Dialect id per voice: needs a listen.** The translation is MSA. Pairing a dialect voice with
   its own id may give dialectal pronunciation of MSA text; pairing it with the MSA id keeps the
   timbre but reads MSA. Compare `out\cuda\voice_*_owndialect` vs `voice_*_msadialect`.
   Recommendation until heard: always pass the MSA id, use the clip only for the voice.
6. **Timing fit, follow-up.** `fix_duration` can also force a clip into its segment slot exactly
   (`min(natural, slot)`), which could replace speed fitting for Habibi. Out of scope now.
7. Dependency weight: torch + CUDA wheels are ~3 GB and capped below torch 2.9. The server venv
   (Python 3.12) can take torch 2.8 cu128, as the spike venv shows.
8. A dub on Habibi takes minutes (≈ 5 s per segment on an RTX 3050). The popup's processing screen
   already shows the TTS step; check that long TTS steps don't hit any client timeout.

## Next steps
1. Install into the server venv (README, "Habibi-TTS"), restart the server.
2. Optional: move `habibi-spike\models\habibi-tts` and `vocos-mel-24khz` into `server\models\`
   to skip the 1.4 GB download.
3. Dub a real video with Habibi in Chrome. Try a long one: the pipeline is a single request, and
   whether Chrome's MV3 service worker keeps it open for 10+ minutes is **unverified**. If it is
   cut, the server cancels and the whole TTS step is lost.
4. Listen to the samples and settle open questions 3 and 5.
5. Commit the server changes.

## Canonical references
- Habibi-TTS: <https://github.com/SWivid/Habibi-TTS>, weights <https://huggingface.co/SWivid/Habibi-TTS>
- Current engines: `server/app/modules/tts/engines/` (`tiny_voca.py`, `openai_compatible.py`)
- TTS routes and schemas: `server/app/modules/tts/routes.py`, `schemas.py`
- Pipeline model handling: `server/app/modules/pipeline/service.py` (`_engine`, `_tts_variant`)
- Client settings: `client/src/modules/settings/` ; onboarding:
  `client/src/modules/dubbing/components/OnboardingScreen.tsx`; job request:
  `client/src/modules/dubbing/services/jobs.ts`
- Related: `docs/features/local-tts-provider/FEATURE_HANDOFF.md`

## Handoff history
- 2026-12-17: planning started; Habibi-TTS researched; plan written; decisions 1, 3, 4 pending.
- 2026-12-17: decision 1 resolved: Unified checkpoint (non-commercial use only).
- 2026-12-17: spike done on the RTX 3050: GPU ≈ 5 s/segment, CPU ≈ 50 s/segment; diacritics
  lengthen clips ~1.7x, fixed by `fix_duration`; samples written for a listening check.
- 2026-12-17: server and client implemented; checked as under Implementation status.

## Habibi "sounds Hebrew" fix (2026-12-21)
- `habibi.py` now strips harakat from the text before synthesis (set `HABIBI_KEEP_HARAKAT=1` to keep them).
- Each voice carries its own dialect id in `VOICES`. Default is still the MSA marker for all voices; set `HABIBI_OWN_DIALECT=1` to use each clip's own dialect.
- Not verified by ear. Compare `habibi-spike/out/cuda/voice_*_owndialect.wav` against `voice_*_msadialect.wav`, and plain against diacritized renders, then pick defaults. This closes the code side of open questions 3 and 5 only.
