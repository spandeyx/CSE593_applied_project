# VideoAvatar voice demo v1.0 — local conversational backend

The deployable part of the project: a Socratic dialogue partner that runs entirely on one laptop (Apple GPU), with no dependency on ASU Sol. It offers terminal conversation, streaming, a voice mode (short spoken-style answers), and a local web server with a browser page for speech in and out. Speech recognition (Whisper) and Socrates' voice (Kokoro) both run on the same computer.

This folder is **new code**. It does not import or modify any frozen research file. It reuses two research pins: the model revision and the S0 v0.2 persona prompt (checked by SHA-256 at start-up). The speech models (Whisper for listening, Kokoro for speaking) are demo-only and pinned by revision. The voice mode texts in `prompts/` are demo-owned and pinned the same way.

## Layout

| Path | Purpose |
|---|---|
| `avatar_demo/config.py` | Defaults (research parity), pinned model and prompt, prompt hash check |
| `avatar_demo/model_identity.py` | Snapshot resolution, structural check, SHA-256 manifest |
| `avatar_demo/backend.py` | `LocalHFBackend`: loads the model once; `prepare` / `generate` (same shape as the integration `Backend` protocol); pure `build_prompt` |
| `avatar_demo/conversation.py` | `Conversation`: per-turn error handling, history rules, JSONL log |
| `avatar_demo/runtime.py` | Shared start-up helpers |
| `avatar_demo/cli.py` | Terminal chat (interactive or scripted) |
| `avatar_demo/bench.py` | Speed measurement |
| `avatar_demo/verify_model.py` | Weight verification against `model_manifest.json` and Hugging Face metadata |
| `avatar_demo/speech.py` | `clean_for_speech` (removes Markdown for text-to-speech) and `SentenceChunker` (streamed text → complete sentences) |
| `avatar_demo/server.py` | Local web server (FastAPI): one model, short sessions, streamed turns, cancel, voice switch, reset; serves `web/` |
| `avatar_demo/transcribe.py` | On-device speech-to-text: WAV upload checks, silence gate, `WhisperTranscriber` (pinned `openai/whisper-small.en`) |
| `avatar_demo/synthesize.py` | On-device text-to-speech: `KokoroSpeaker` (pinned `hexgrad/Kokoro-82M`, weights checked by SHA-256 at start), WAV encoding |
| `web/` | Browser page (plain HTML, CSS and JavaScript; no dependencies): push-to-talk, spoken answers, typed fallback; `recorder-worklet.js` passes microphone audio to the page |
| `avatar_demo/style_check.py` | Measures answer length, questions, Markdown and time to first spoken sentence with voice mode off and on |
| `prompts/` | Demo-only voice mode texts, each SHA-256 pinned in `config.py`: `voice_style_v1_0.txt` (rules after the unchanged S0 prompt), `voice_turn_reminder_v1_0.txt` (one-line reminder on the latest user message), `voice_style_v1_1.txt` (measured, not used; see "Voice mode") |
| `tests/` | CPU unit tests (no model needed) and the 10-turn script fixture |
| `tests_integration/` | Real-model tests (prompt structure, EOS and limit handling, streaming = non-streaming, cancellation, recovery), real speech-to-text tests (questions spoken by macOS `say`) and real voice tests (Kokoro's speech transcribed back by Whisper); enabled with `VOICE_DEMO_REAL_MODEL=1` |
| `model_manifest.json` | SHA-256 and size of every file in the pinned model snapshot (verified against Hugging Face metadata on 2026-11-30) |
| `requirements.txt` / `requirements.lock.txt` | Top-level pins / exact resolved package set of `.venv-demo` |
| `requirements-voice.txt` / `requirements-voice.lock.txt` | Voice output packages (two-step install, see Setup) / exact packages they added |
| `runtime_outputs/` | Session logs and benchmarks (ignored by Git) |

## Setup (done on 2026-11-30)

```bash
/opt/homebrew/bin/python3.14 -m venv .venv-demo
```

```bash
.venv-demo/bin/python -m pip install -r apps/voice_demo_v1_0/requirements.txt
```

```bash
hf download Qwen/Qwen3-4B-Instruct-2507 --revision abcc171021d4f320b2e7f47c6f0deca67ded870c
```

Speech recognition model (about 970 MB; added 2026-12-01). Without it the server still starts, and voice input falls back to the browser's own recognition:

```bash
hf download openai/whisper-small.en --revision e8727524f962ee844a7319d92be39ac1bd25655a model.safetensors config.json generation_config.json preprocessor_config.json tokenizer.json tokenizer_config.json vocab.json merges.txt normalizer.json added_tokens.json special_tokens_map.json
```

Voice output (added 2026-12-01): packages, then the voice model (about 330 MB). Without them the server still starts, and answers are read by the browser's built-in voices. The second command is separate because `kokoro` and `misaki` declare Python < 3.13; see the comment in `requirements-voice.txt`.

```bash
.venv-demo/bin/python -m pip install -r apps/voice_demo_v1_0/requirements-voice.txt
```

```bash
.venv-demo/bin/python -m pip install --no-deps --ignore-requires-python kokoro==0.9.4 misaki==0.9.4
```

```bash
hf download hexgrad/Kokoro-82M --revision f3ff3571791e39611d31c381e3a41a3af07b4987 config.json kokoro-v1_0.pth voices/bm_george.pt voices/bm_lewis.pt voices/bm_daniel.pt voices/bm_fable.pt voices/am_michael.pt voices/am_onyx.pt voices/am_eric.pt voices/am_adam.pt voices/am_fenrir.pt voices/am_puck.pt
```

Run all commands below from `apps/voice_demo_v1_0/` with the repository's `.venv-demo` interpreter.

## Use

```bash
../../.venv-demo/bin/python -m unittest discover -s tests
```

```bash
VOICE_DEMO_REAL_MODEL=1 ../../.venv-demo/bin/python -m unittest discover -s tests_integration
```

Quality gate (must pass before every commit; tools pinned in `requirements-dev.txt`, settings in `pyproject.toml`; code targets Python 3.11+):

```bash
../../.venv-demo/bin/ruff check . && ../../.venv-demo/bin/ruff format --check . && ../../.venv-demo/bin/mypy
```

```bash
../../.venv-demo/bin/python -m avatar_demo.verify_model
```

```bash
../../.venv-demo/bin/python -m avatar_demo.cli chat
```

```bash
../../.venv-demo/bin/python -m avatar_demo.cli chat --script tests/fixtures/ten_turns.json
```

```bash
../../.venv-demo/bin/python -m avatar_demo.server
```

```bash
../../.venv-demo/bin/python -m avatar_demo.cli chat --voice
```

```bash
../../.venv-demo/bin/python -m avatar_demo.style_check
```

```bash
../../.venv-demo/bin/python -m avatar_demo.bench --runs 3
```

## Browser demo

Start the server (above; the model loads in about 5 s, then a short warm-up), then open <http://127.0.0.1:8000> in any current browser (Chrome, Edge, Safari, Firefox, Brave, Arc) on this computer.

- **Talk:** press **Speak**, ask your question, then pause (about 1.3 s) or press **Send**. A ring around the button shows that the microphone hears you. The recording is turned into text on this computer (see "Voice input"), shown as your message, and answered; the answer appears as it is generated and is read aloud sentence by sentence (the sentence being read is highlighted). If nothing is said for 8 seconds, listening stops; a question can be up to 30 seconds long.
- **Microphone permission:** the browser asks on the first press. If the microphone is blocked, the button shows a crossed-out microphone ("Mic blocked"); pressing it shows how to allow it in Chrome/Edge or Safari and in macOS settings. The page also handles: no microphone, a microphone busy or blocked by macOS, no speech heard, speech that could not be understood, a browser that cannot record audio (button disabled; typing works) and a non-secure link (voice needs https or this computer's own address). Permission changes are picked up without a reload, and each press asks the browser again.
- **Start:** three example questions on the empty page can be pressed to begin.
- **Type:** the text box always works.
- **Interrupt:** Stop or Esc stops speech and generation (Esc also discards a recording in progress); pressing the microphone while Socrates speaks does the same and starts listening.
- **New conversation** clears the history. **Short spoken answers** switches voice mode (on by default). **Read answers aloud** mutes or unmutes speech.
- **Privacy:** audio goes only to the server on this computer and is not stored; only the recognised text is logged, as the user's turn. Answers are spoken by a voice made on the same computer (see "Voice output"); nothing is sent to an outside service.

Server behaviour (each covered by `tests/test_server.py`, which runs a real HTTP server with a fake model):
- The model is loaded once; every browser tab gets its own session (random 128-bit id). Sessions expire after 1 hour without use; at most 50 exist at once, and a session with a running answer is never removed.
- A turn is streamed as JSON lines: `text` (for the screen), `sentence` (complete sentence without Markdown, for speech) and a final `done`. The spoken sentences together equal the final answer; a tail cut off at the token limit or by an interruption is neither shown nor spoken.
- One answer at a time per session (a second request gets 409); different sessions wait for the shared model in turn.
- If the browser disconnects, generation stops at the next token.
- Messages over 4,000 characters are rejected (422); 2,001–4,000 characters get a polite fallback answer.
- `/api/transcribe` accepts only mono 16-bit 16 kHz WAV up to 30 seconds (422 for other formats, 413 when larger, checked before the body is read); errors never expose internal details (500 with a plain message).
- `/api/sessions/{id}/speech` returns one sentence as a WAV file (24 kHz); it needs a live session (404 otherwise), accepts 1–1,000 characters (422 otherwise), returns 503 when no voice is loaded and 500 with a plain message on failure.
- The server listens on 127.0.0.1 only. A public link is not part of this version.

## Voice input (2026-12-01)

The page records the microphone itself (an audio worklet), converts the recording to 16 kHz with the browser's own resampler and uploads it as one WAV file per question. The server transcribes it with `openai/whisper-small.en` @ `e8727524` on the same GPU as the language model; one shared lock keeps the two from running at the same time. The browser's built-in recognition (Web Speech API) remains only as a fallback when Whisper is not installed or the server is started with `--speech-input browser`.

Why: the browser's recognition works only in Chrome, Edge and Safari, sends audio to the browser maker's cloud service, and fails with a "network" error in Brave, Arc and on networks that block that service (observed on 2026-12-01). Recording works in every current browser, and the audio never leaves the computer running Socrates.

Safeguards:
- Silence or faint noise is never transcribed (Whisper invents text such as "Thank you." for silence): the server requires at least 120 ms above about −46 dBFS, and the page sends nothing if it heard no speech.
- Sound annotations such as `[BLANK_AUDIO]` or `(music)` are removed; text without words is treated as "not understood".
- Full precision (float32). In float16, one of about 300 test decodes once returned "All right." for a different question; this was not reproduced in 240 later float16 decodes, but correctness outweighs the 0.1 s saved.

Measured on the M5 (2026-12-01):
- `tests_integration/test_real_speech.py`: four questions spoken by macOS `say` transcribed word for word, six runs in a row; silence and noise give no text.
- Stress: 60 of 60 spoken questions exact (float16) and 120 of 120 exact decodes in float32; median 0.21 s per question in float32 (0.09 s in float16).
- In the browser, real server and models: three spoken turns transcribed exactly; from the end of the pause to the question appearing took 0.30–0.40 s (resampling, upload and transcription); the answers then took about 5 s each. Socrates answered the third question ("What did I say courage was a moment ago?") from the conversation history. Pressing the microphone while an answer was being generated stopped it, and the new spoken question was transcribed and answered.

## Voice output (2026-12-01)

Socrates' answers are spoken by `hexgrad/Kokoro-82M` @ `f3ff3571` (82 million parameters, Apache-2.0), voice `am_michael` (American English, male; chosen by the user over the first default, `bm_george`), running on the CPU of the computer that runs the server. Weights SHA-256 `496dba11…` (equal to Hugging Face's) is checked at every start. The page requests each sentence as soon as the turn stream delivers it and plays the WAV files in order through Web Audio, so the next sentence is usually ready before the current one ends. The browser's built-in voices (`speechSynthesis`) remain as a fallback: when the voice is not installed, when the server is started with `--speech-output browser`, or for the rest of the visit if a sentence request fails (the page then shows a short notice).

Why: the browser's voices differ between computers, and on a Mac without extra voices installed the best available English voice is "Samantha", an old voice that sounds flat (reported by the user on 2026-12-01). Kokoro gives every listener the same, natural-sounding voice in any browser.

Choosing a voice: `--tts-voice NAME` with any downloaded voice (`bm_` British male, `am_` American male; `bf_`/`af_` female voices can be downloaded the same way). Each voice is a 0.5 MB file in the same snapshot.

Why the CPU: the language model holds the GPU for a whole answer, so a voice on the GPU could only start after the answer is finished. On the CPU, sentence 1 is spoken while sentence 2 is generated.

Measured on the M5 (2026-12-01):
- All ten downloaded male voices were transcribed back word for word by Whisper from a two-sentence Socrates answer (12 s of speech); the old Samantha voice also was. Synthesis runs at about 11 times real time: about 0.5 s for a sentence of 5 s.
- `tests_integration/test_real_voice.py` (run with `HF_HUB_OFFLINE=1`, so nothing is downloaded): three sentences transcribed back word for word, each made in under a third of its spoken length; over HTTP the same.
- In the browser, real server and models: speech starts 0.5–0.7 s after a sentence arrives; consecutive sentences follow with about 0.05 s between them; a new question during speech stops it at once, and the next answer is spoken normally.
- Cost: while the voice is synthesizing, generation slows from 13.5 to about 10.4 tokens per second (CPU shared; measured with continuous synthesis, 4 threads; 2 threads did not help). In a real turn the voice works only in short bursts and the text stays far ahead of the speech, so this is not audible.
- With the voice failing on purpose (fake server): the page switched to the browser's voice, read both sentences in order and showed the notice.

## Behaviour guarantees

- A turn never crashes the session. Empty input, over-long input, literal control tokens, an over-budget prompt, a model error (for example out of memory) and an empty model answer each return a short fallback answer; the next turn works normally.
- Only real model answers enter the history. Fallback text never does.
- When the prompt would exceed 4,096 tokens, the oldest complete user/assistant pairs are left out of that prompt (as in S0). The stored history is capped at 50 pairs.
- An answer cut off by the token limit is trimmed back to its last complete sentence; the raw text is kept in the log.
- Streaming (`Conversation.turn(..., on_text=callback, cancel=event)`) gives the same final answer as non-streamed generation. An interruption stops generation before the next token; only the complete sentences already produced enter the history. A failing consumer (for example a disconnected browser) stops generation and leaves the backend usable.
- Every turn is logged as one JSON line (`runtime_outputs/sessions/*.jsonl`), with the prompt SHA-256 but not the prompt text.
- Voice mode is off by default and can be switched per session (`--voice`, or `/voice on` and `/voice off` in the terminal chat). When on: the system message is the unchanged S0 prompt, a blank line, then the voice style rules; the latest user message in the prompt gets the one-line voice reminder (the history and the log keep the user's original words); the answer budget is 192 tokens. When off, prompt and budget are exactly those of the research S0 runtime. The history is kept across a switch, and each switch and turn records the mode in the log.
- Every result carries `speech_text`: the answer with Markdown removed, ready for text-to-speech.
- Turns of one session run one at a time: `turn` and `reset` share a lock, so a server can call them from several threads without interleaving the history. A voice-mode switch applies from the next turn; each result and log record carries the mode its turn started with.

## Differences from the research runtimes

| Item | Research S0/S1 (`src/inference/s0_cli_v0_2.py`) | This demo | Reason |
|---|---|---|---|
| Device | CUDA required | Apple GPU (MPS), CUDA or CPU; `PYTORCH_ENABLE_MPS_FALLBACK=1` | Runs on the laptop |
| Model loading | `device_map="auto"` | `.to(device)` | MPS |
| Limit flag | `len(new) >= max_new_tokens` | Also requires that the last token is not EOS | Fixes EC-29 |
| Over-long turn | `ValueError` ends the session (LD-04) | Fallback answer; session continues | Robustness |
| Limit-truncated answer | Shown as is | Trimmed to the last complete sentence | Spoken output |
| Control tokens in user text | Not checked | Refused (as in the foundation runtime) | UC-05 |
| Weight identity | Revision directory only (DL-27) | SHA-256 manifest of every snapshot file, checked against Hugging Face metadata | Integrity |
| Prompt, template, decoding | Same | Same: S0 v0.2 prompt (hash-checked), native template without thinking, greedy, 384 / 4,096 tokens | Parity |
| Voice mode (off by default) | Not present | Voice style rules added after the unchanged S0 prompt; one-line reminder on the latest user message (prompt only); answer budget 192 tokens | Spoken answers must be short; the S0 prompt's own guidance ("roughly 60–150 words", one question) is not followed reliably, and cutting answers at a token limit removes the closing question. Measurements below. |

Numerical results on MPS can differ slightly from CUDA results (different kernels), so demo transcripts are not research evidence.

## Voice mode measurements (2026-12-01)

`python -m avatar_demo.style_check` on two development scripts (`tests/fixtures/voice_style_turns.json`, 8 turns on justice; `tests/fixtures/ten_turns.json`, 10 turns), M5 (MPS), greedy decoding. Combined over 18 turns; no answer hit the token limit in any configuration. These are development measurements, not research evidence.

| Configuration | Median words (justice / ten turns) | Answers with at most one question | Answers ending with a question | Median time per answer |
|---|---|---|---|---|
| Text mode (= research S0) | 142 / 170 | 4 of 18 | 14 of 18 | 15.7 s / 18.7 s |
| Voice style v1.0 only | 61 / 52 | 9 of 18 | 10 of 18 | 6.6 s / 6.2 s |
| Voice style v1.1 only (stricter wording) | 49 / 54 | 8 of 18 | 12 of 18 | 5.9 s / 6.6 s |
| **Voice style v1.0 + per-turn reminder (active)** | **36 / 42** | **13 of 18** | 18 of 18 | **4.5 s / 4.9 s** |

Findings:
- Rules in the system message shorten answers by about two thirds, but do not stop "question barrages" (two to five questions in one answer). Stricter wording (v1.1) made no difference.
- The one-line reminder on the latest user message is followed much more reliably. One of the remaining five multi-question answers is a requested list of questions ("What question should I ask myself …").
- With the reminder, every answer ends with a question. Making the question explicitly optional did not change this in a trial, so it is accepted: in speech, a closing question also hands the turn to the user. The research S0 already ends 14 of 18 answers with a question.
- Time to the first spoken sentence is about 2–2.5 s in every configuration (prompt processing); voice mode mainly shortens the total answer.
- One answer used italics (`*Republic*`); `speech_text` removes them before text-to-speech.
