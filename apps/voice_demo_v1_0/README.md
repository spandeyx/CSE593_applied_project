# VideoAvatar voice demo v1.0 — local conversational backend

The deployable part of the project: a Socratic dialogue partner that runs entirely on one laptop (Apple GPU), with no dependency on ASU Sol. It offers terminal conversation, streaming, a voice mode (short spoken-style answers), and a local web server with a browser page for speech in and out. Speech recognition (Whisper) and Socrates' voice (Kokoro) both run on the same computer. The page has two modes: Conversation gives the fast plain answer to every turn and marks answers about Plato's dialogues as not checked; Sources answers those questions with the S1 system of the comparison, with the passages shown (see "Plato's texts").

This folder is **new code**. It modifies no frozen research file. It reuses two research pins: the model revision and the S0 v0.2 persona prompt (checked by SHA-256 at start-up). Sources mode imports the frozen S1 runtime (integration v1.0 and grounded policy v1.1) read-only from the repository, checked against its SHA-256 pins. The speech models (Whisper for listening, Kokoro for speaking) are demo-only and pinned by revision. The voice mode texts in `prompts/` are demo-owned and pinned the same way.

## Layout

| Path | Purpose |
|---|---|
| `avatar_demo/config.py` | Defaults (research parity), pinned model and prompt, prompt hash check |
| `avatar_demo/model_identity.py` | Snapshot resolution, structural check, SHA-256 manifest |
| `avatar_demo/backend.py` | `LocalHFBackend`: loads the model once; `prepare` / `generate` (same shape as the integration `Backend` protocol); pure `build_prompt` |
| `avatar_demo/conversation.py` | `Conversation`: per-turn error handling, history rules, JSONL log, voice switch, Conversation and Sources modes |
| `avatar_demo/grounded.py` | Plato's texts: `GroundedEngine` runs the frozen S1 turn (`integration_v1_1.handle`) on the loaded model; per-turn routing; the passages behind each answer, grouped into cards; plainer decline messages |
| `avatar_demo/demo_checks.py` | The frozen S1 checks with three known false positives corrected |
| `avatar_demo/check_comparison.py` | Exact versus corrected checks on 20 new source questions, real model |
| `avatar_demo/runtime.py` | Shared start-up helpers |
| `avatar_demo/cli.py` | Terminal chat (interactive or scripted) |
| `avatar_demo/bench.py` | Speed measurement |
| `avatar_demo/verify_model.py` | Weight verification against `model_manifest.json` and Hugging Face metadata |
| `avatar_demo/speech.py` | `clean_for_speech` (removes Markdown for text-to-speech) and `SentenceChunker` (streamed text → complete sentences) |
| `avatar_demo/server.py` | Local web server (FastAPI): one model, short sessions, streamed turns, cancel, voice and mode switches, reset; serves `web/` |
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
- **Modes:** **Conversation** (the start) answers every turn at once; an answer about Socrates, Plato or a dialogue carries the note "Not checked against Plato's text." and the button **Ask again with sources**. **Sources** answers those questions from the dialogues, checked, with the passages shown in cards under the answer; the markers in the answer ([E2]) open their passage. A note under the controls describes the current mode (see "Plato's texts").
- **Privacy:** audio goes only to the server on this computer and is not stored; only the recognised text is logged, as the user's turn. Answers are spoken by a voice made on the same computer (see "Voice output"); nothing is sent to an outside service.

Server behaviour (each covered by `tests/test_server.py`, which runs a real HTTP server with a fake model):
- The model is loaded once; every browser tab gets its own session (random 128-bit id). Sessions expire after 1 hour without use; at most 50 exist at once, and a session with a running answer is never removed.
- A turn is streamed as JSON lines: `text` (for the screen), `sentence` (complete sentence without Markdown, for speech) and a final `done`. The spoken sentences together equal the final answer; a tail cut off at the token limit or by an interruption is neither shown nor spoken.
- One answer at a time per session (a second request gets 409); different sessions wait for the shared model in turn.
- If the browser disconnects, generation stops at the next token.
- Messages over 4,000 characters are rejected (422); 2,001–4,000 characters get a polite fallback answer.
- `/api/transcribe` accepts only mono 16-bit 16 kHz WAV up to 30 seconds (422 for other formats, 413 when larger, checked before the body is read); errors never expose internal details (500 with a plain message).
- `/api/sessions/{id}/speech` returns one sentence as a WAV file (24 kHz); it needs a live session (404 otherwise), accepts 1–1,000 characters (422 otherwise), returns 503 when no voice is loaded and 500 with a plain message on failure.
- Modes: `/api/health` reports `"answers"` (`modes`, `s1` or `plain`), `"modes"` (`["conversation", "sources"]` when switchable), and `"sources": "available"` with the searchable works (`source_works`), or `"unavailable"` (then every answer is plain). `POST /api/sessions` takes `"mode"` and `POST /api/sessions/{id}/mode` switches it from the next turn (409 for Sources when the server does not offer the modes; on an `s1` or `plain` server the answers stay as they are). A grounded turn streams `{"type": "status", "status": "source"}`, the holding sentence (Sources mode only), no text, then the checked answer's sentences, then `done` with `sources` (passages cited) or `passages` (passages found for a declined source question), `source_cards` (the same passages grouped with their context), `route`, `answers` and, in Conversation mode, `note`. The frozen turn record is logged but never sent to the browser.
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

## Plato's texts (two modes, 2026-12-03)

The page has two modes, switched by the **Conversation / Sources** control in the header (`--answers modes`, the default). The mode applies from the next turn; the history is kept across a switch.

| Turn | Conversation (the start) | Sources |
|---|---|---|
| Plain reasoning ("Is courage the same as having no fear?") | The plain answer (S0: the persona prompt, no passages), streamed; voice mode applies | The same |
| Source question ("In the Apology, why does Socrates say he is wiser?") | The plain answer at once, with the note "Not checked against Plato's text." and the button **Ask again with sources**, which switches to Sources and asks the same question again | The S1 answer, shown only after its checks (about half a minute; meanwhile Socrates says "Let me check the dialogues."), with the passages it cites; if no answer passes, a decline with the passages found |
| Question naming a text that is not indexed (the Republic, Phaedo, Symposium, Xenophon, ...) | The plain answer, with a note that the text is not among the dialogues that can be searched | A message naming the dialogues that can be searched; it does not enter the history |

The two modes exist because a checked answer takes 20–45 seconds, too slow for a conversation, while a plain answer starts in about a second. Conversation mode keeps the talk fluent and says plainly which answers are not checked; Sources mode is for questions about the texts.

**Routing** (`GroundedEngine.route`; in Conversation mode it only chooses the note). S1's own rule from the comparison (frozen `choose_mode` and the retrieval's explicit work): a turn is a source question when it, or the previous user turn, mentions Socrates, Plato, Xenophon, a dialogue, a quotation or a source, or one of the works. Two demo rules are added:
1. A question that names a speaker of the nine dialogues who is not also a title (Nicias, Callicles, Polus, Critias, Meletus, Anytus, Chaerephon, Lysimachus, Melesias, Menexenus) is a source question, and so is its follow-up. S1 treated such a question as plain reasoning.
2. A question that names a text not in the index (case-sensitive titles: Republic, Phaedo, Symposium, Phaedrus, Theaetetus, Timaeus, Ion, Euthydemus, Parmenides, Philebus, Cratylus, Memorabilia, Nicomachean Ethics) and no indexed dialogue is "not indexed"; so is any question naming Xenophon. Without this rule S1 retrieves passages from the other dialogues and declines or answers from the wrong work. "Laws", "Sophist", "Statesman", "Critias" and "Menexenus" are not in the list: they are ordinary words or speakers in the indexed dialogues (the Laws speak in the Crito).

**The S1 answer** is S1 of the S0–S4 comparison v1.2: Qwen3-4B-Instruct-2507 with BM25 retrieval over Jowett's Plato (3,566 passages from nine dialogues: Apology, Charmides, Crito, Euthyphro, Gorgias, Laches, Lysis, Meno, Protagoras) and grounded policy v1.1. `grounded.py` runs the function that produced every S1 turn of the comparison, `integration_v1_1.handle`, from the frozen files (`experiments/s1_s3/integration_v1_0/`, `experiments/s1_s3/integration_v1_1/`; SHA-256 checked at start-up; if any differs, Sources mode is unavailable and every answer is plain). Retrieval, the grounded system prompt, the payload, the corrective retry, the fallbacks and the history rule are that code. The demo's model is the backend, behind the frozen backend protocol: same model, revision, chat template and prompt trimming (a test checks that the prompts equal those of the research code, including trimming), greedy decoding, 384 new tokens, 4,096 input tokens and the research token-limit flag.

**Corrected checks** (`demo_checks.py`). The frozen checks have three known false positives. The demo runs the frozen checks first and lifts a finding only when its cause is one of these:
1. **Quotation formatting.** The frozen check compares characters exactly, so a correct quotation is rejected when it differs from the excerpt only in form: the Gutenberg excerpts keep the line breaks of the printed text; the model writes typographic apostrophes and quotation marks (’ “ ”) where Jowett has straight ones; it capitalises the first word of a quotation taken from mid-sentence (or the reverse); it puts a comma, full stop, colon or semicolon before the closing quotation mark. Corrected: a quotation counts as one of a cited excerpt when it matches after runs of whitespace become one space, typographic marks become straight ones, one such closing mark is dropped and the case of its first letter is ignored. Every other character must match: an altered word, an omission marked with "...", a changed case inside the quotation, an added question mark and a quotation of an uncited passage are still rejected.
2. **A title used as an ordinary word.** "apology", "republic" and "symposium" in lower case are common nouns, not references to a work (for `NO_SOURCE_CITATION` outside source mode, and for the quote rule's test "does the answer refer to a source").
3. **Interval notation** such as `[10:00, 10:25)` or `[0, 1]` is mathematics, not citation syntax.

Any other finding in the same draft still rejects it, and the decision order is the frozen one. Each lifted finding is logged with the turn (`demo_corrections`). The frozen `handle` and `run_turn` run unchanged (the same code objects) with only the check they call swapped; tests check this, and that the result equals the frozen one whenever no correction applies. `--answers s1` keeps the exact frozen checks.

Replay of every recorded S1/S3 draft with both checks (no generation; comparison v1.2 development run, integration live run, the demo's own sessions): the frozen replay reproduces every recorded decision of the research runs, and the corrected check changes only drafts with one of the three causes. Development set: S1 2 of 4 declines and S3 1 of 3 would have been answered at the first attempt (an interval answer and an "apology" answer). The private benchmark outputs were not replayed.

In Sources mode S1 runs only source questions, so correction 1 is the one that matters there. Corrections 2 and 3 concern plain-reasoning answers: in source mode every answer must cite, so correction 2 has no effect, and interval notation is rare. Both development cases above were plain-reasoning turns, which the demo answers with S0.

**Exact versus corrected checks on 20 new source questions** (`python -m avatar_demo.check_comparison`; real model on the M5, 2026-12-03; records in `runtime_outputs/check_comparison/20261203T224249Z.jsonl`). All 20 were routed as source questions (two by the speaker rule). The run used correction 1 for line breaks only:
- Exact checks: 6 of 20 answered, median 43 s per question.
- Corrected (line breaks only): 12 of 20 answered, median 36 s. Every quotation in the six extra answers is Jowett's text.
- Corrected (all formatting, as the demo now runs): **14 of 20**, from replaying the recorded drafts. The replay is exact for these turns: decoding is greedy, a first draft does not depend on the checks, and a retry prompt depends only on the first draft's findings, which the wider correction leaves unchanged where a second draft was replayed. Three drafts change: the oracle question is answered at the first attempt instead of the second; "Quote what Socrates says in the Apology about the unexamined life" is answered with the correct quotation (it had a capital first letter); the Meno question below is answered.

Every answer was read (2026-12-03):
- Sound (5): Nicias's definition of courage, Laches's first definition, why Socrates refuses exile, what Crito fears people will think, the unexamined life.
- Small slips (2): Socrates' role in Athens calls him a "private teacher" (in the Apology he denies being anyone's teacher); the oracle answer says the excerpts do not give the oracle's words and only infers them (retrieval did not find Chaerephon's question).
- Retrieval miss reported as absence (1): "How does Meno describe the effect Socrates has on him?" says the text has no such description; the passage (the torpedo fish) was not retrieved.
- Misreadings that no mechanical check catches (6): the Gorgias answer says Socrates challenges the view that doing injustice is worse, the reverse of the passage it cites; the Euthyphro answer gives the gods' disagreement as the reason the first definition fails (Socrates rejects it as an example, not a definition); the Protagoras answer on teaching virtue is muddled; the Prometheus and Epimetheus answer says the excerpts hold no such story; the Lysis answer garbles the conclusion; the Meno geometry answer gets the geometry wrong. Of these, only the Gorgias answer was made visible by the corrections; the frozen checks accepted the other five.
- Still declined (6): altered, spliced ("...") or uncited quotations (2); several findings in both attempts (3); Callicles, because retrieval found no passage from the Gorgias (1).

**The passages shown** (`group_passages`). The index holds single speaker turns (median 69 characters; a third are under 40), so a cited line such as "BOY: Yes." means nothing alone. Under an answer:
- Cited passages of one dialogue that lie within 4 passages of each other (and span fewer than 14) form one card, in the dialogue's order, with the passages between them shown as context (muted). When the first cited line is shorter than 120 characters, the line before it is shown too. A context line over 400 characters is shortened at a word, with "…".
- Cited lines carry their marker ([E2]) and a gold border; the speaker is shown in small capitals. A cited line is the exact excerpt the model saw; "…" marks where that excerpt was cut from a longer passage.
- The markers in the answer are buttons: pressing one opens the sources and highlights its line.
- A decline shows the passages found, grouped the same way. Nothing is hidden or reordered by relevance: the checks verify markers and quotations, not whether a passage supports the sentence that cites it, so the page shows every cited passage in its context and lets the reader judge.
- Answers render `*italic*` and `**bold**` as such (built as page elements, never as HTML), and Markdown is removed from speech.

Browser checks (2026-12-03, real model):
- Sources mode: a plain question was answered in 7 s and spoken; "What did Nicias say courage is?" was routed by the speaker rule and declined in 39 s with its four Laches passages shown (the first draft was rightly rejected: it said the soothsayer has the knowledge Nicias means, citing a line where Nicias asks a question). "What is justice in the Republic?" got the not-indexed message at once. "In the Meno, what does the demonstration with the slave boy show?" was answered with five cited passages; shown as single lines, three were only "BOY: Yes." or "BOY: I do." and one was about virtue in a child and a slave, not the demonstration. The cards above were designed for this: the same answer is shown as one Meno card of 11 lines with the exchange around the boy's replies.
- Both modes: in Conversation, "In the Apology, why does Socrates say he is wiser than others?" was answered in 6.3 s with the note. **Ask again with sources** switched to Sources and answered in 23.5 s at the first attempt, citing [E2] and [E5], shown together in one Apology card; the marker buttons highlight their lines; italics render; the holding sentence and the answers were spoken; no errors in the browser console.

Limitations:
- **Declines remain.** S1 fell back on 14 of 50 private-benchmark turns; the corrections remove only the three known causes. A declined source question shows the passages found.
- **Checks are not semantic.** A cited answer can still misread its source (six of 20 above), and an uncited sentence in a cited answer is not checked: the Apology answer above ends "what he calls *episteme*", a word Jowett's text does not use and a claim no passage supports. Relevance of each cited passage is not checked either; the cards make it visible.
- **Conversation answers are not checked against sources.** In the private benchmark, S0 had 10 serious source flags and S1 none. The note marks the turns that S1 would have answered from the texts.
- **Routing is by words, not meaning.** A question about the Republic's content that does not name it ("the allegory of the cave") is plain reasoning; "Is a republic the best government?" is a source question (S1's rule ignores case) and usually declines.
- The holding sentence is spoken but not shown: the one exception to "the spoken sentences equal the answer".
- Voice mode does not apply to S1 answers: they keep S1's length.
- Apple GPU instead of the comparison's A100: greedy decoding can choose different tokens on different hardware, so answers can differ from the comparison's.

`--answers s1` answers every turn with the exact S1 system and its own routing, with no switch (as in the comparison; start a new conversation for a turn exactly as in the study). `--answers plain` does not load Plato's texts and gives plain answers only.

## Behaviour guarantees

- A turn never crashes the session. Empty input, over-long input, literal control tokens, an over-budget prompt, a model error (for example out of memory) and an empty model answer each return a short fallback answer; the next turn works normally.
- Only real model answers enter the history. Fallback text never does. (S1 answers follow S1's own history rule instead; see below.)
- When the prompt would exceed 4,096 tokens, the oldest complete user/assistant pairs are left out of that prompt (as in S0). The stored history is capped at 50 pairs.
- An answer cut off by the token limit is trimmed back to its last complete sentence; the raw text is kept in the log.
- Streaming (`Conversation.turn(..., on_text=callback, cancel=event)`) gives the same final answer as non-streamed generation. An interruption stops generation before the next token; only the complete sentences already produced enter the history. A failing consumer (for example a disconnected browser) stops generation and leaves the backend usable.
- Every turn is logged as one JSON line (`runtime_outputs/sessions/*.jsonl`), with the prompt SHA-256 but not the prompt text.
- Voice mode is off by default and can be switched per session (`--voice`, or `/voice on` and `/voice off` in the terminal chat). When on: the system message is the unchanged S0 prompt, a blank line, then the voice style rules; the latest user message in the prompt gets the one-line voice reminder (the history and the log keep the user's original words); the answer budget is 192 tokens. When off, prompt and budget are exactly those of the research S0 runtime. The history is kept across a switch, and each switch and turn records the mode in the log.
- Every result carries `speech_text`: the answer with Markdown removed, ready for text-to-speech.
- Turns of one session run one at a time: `turn` and `reset` share a lock, so a server can call them from several threads without interleaving the history. A voice-mode switch applies from the next turn; each result and log record carries the mode its turn started with.
- Sources mode (each covered by `tests/test_grounded.py`, `tests/test_demo_checks.py`, `tests/test_conversation.py` and `tests/test_server.py`): with exact checks the turn record is exactly that of the frozen `handle`, apart from the retrieval's own timing field (checked with the real index), and with corrected checks it is the same whenever no correction applies; input checks run before routing; a stopped or failed S1 turn leaves the history unchanged; the history follows the frozen rule, including S1's decline messages; a message about a text that is not indexed stays out of the history; the spoken text has no `[E1]` markers; the mode, the route and, for S1 turns, the frozen record are logged with every turn, and each mode switch is logged. The mode is fixed when a turn starts; a switch applies from the next turn. A failure of the router in Conversation mode costs only the note. S1 turns of different sessions run one at a time.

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
| Two modes (default) | S0 and S1 are separate systems; S1 = frozen integration `Context` + policy v1.1 `handle` on the A100 | Conversation: S0 for every turn, with a note on source questions. Sources: each turn routed by S1's rule plus two demo rules; plain reasoning gets S0, source questions S1 (its S3 adapter check skipped: S1 uses no adapter) with three known false positives of its checks corrected; decline messages reworded on screen only; generation can be stopped | Checked answers take half a minute: too slow for conversation, needed for questions about the texts |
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
