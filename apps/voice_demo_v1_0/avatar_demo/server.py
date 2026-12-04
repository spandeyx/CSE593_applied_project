"""Local web server for the voice demo: the model is loaded once and shared by short sessions.

python -m avatar_demo.server                  # then open http://127.0.0.1:8000
python -m avatar_demo.server --port 8001

API (JSON):
  GET  /api/health                            model and server state
  POST /api/sessions            {"voice": b, "mode": m}  -> {"session_id", "voice", "answers"}
  POST /api/sessions/{id}/turn  {"text": s}   -> stream of JSON lines (below)
  POST /api/sessions/{id}/cancel              stop the running answer
  POST /api/sessions/{id}/voice {"on": b}     switch voice mode (from the next turn)
  POST /api/sessions/{id}/mode  {"mode": m}   switch "conversation" / "sources" (from the next turn)
  POST /api/sessions/{id}/reset               new conversation in the same session
  POST /api/sessions/{id}/speech {"text": s} -> WAV audio of one sentence (Socrates' voice)
  POST /api/transcribe          WAV bytes     -> {"text", "audio_seconds", "elapsed_seconds"}

Voice input: the page records the microphone and uploads a WAV file (mono,
16-bit, 16 kHz, at most 30 s), transcribed on this computer by Whisper
(transcribe.py). `/api/health` reports "speech_input": "local" when that is
available, else "browser" (the page then uses the browser's own recognition).

Voice output: the page asks for each spoken sentence as a WAV file, made on
this computer by Kokoro (synthesize.py), and plays them in order.
`/api/health` reports "speech_output": "local" when that is available, else
"browser" (the page then uses the browser's built-in voices).

Answers (--answers). "modes" (default): each session has two modes, switched
by the page. "conversation" (the start): every turn is the plain (S0) answer,
streamed; a turn that S1 would answer from Plato's texts carries a `note` that
the answer is not checked against them. "sources": each turn is routed as S1 of
the S0-S4 comparison routes it: plain reasoning gets the plain answer; a source
question gets the grounded S1 answer (grounded.py), checked before it is shown,
with the frozen checks' known false positives corrected (demo_checks.py); a
question naming a text the index does not hold gets a message saying so.
"s1": every turn is the exact S1 system (frozen checks), no switch. "plain":
Plato's texts are not loaded; every turn is the plain answer. `/api/health`
reports "answers", "sources" ("available" or "unavailable") and the searchable
works; if Plato's texts cannot be loaded, the server answers plainly.

Turn stream, one JSON object per line:
  {"type": "status", "status": s}     a grounded turn has started (no text follows);
                                      s is "source" (sources mode) or "grounded" (answers "s1")
  {"type": "text", "text": ...}       generated text as it arrives (for the screen)
  {"type": "sentence", "text": ...}   a complete sentence without Markdown (for speech)
  {"type": "done", ...}               the final result; always the last line

The spoken sentences together equal the final answer: a tail cut off at the
token limit or by an interruption is neither shown nor spoken. One exception:
a source question in sources mode first speaks a holding sentence (HOLDING_SENTENCE),
not shown, while the answer is checked. A grounded answer is sent only after
the checks: no text events, then its sentences, then "done" with the cited
passages ("sources") or, when it declines, the passages found ("passages"). If the browser disconnects,
generation stops. The server binds to 127.0.0.1 by default.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import secrets
import sys
import threading
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from .config import APP_DIR, DemoConfig
from .conversation import FALLBACKS, Backend, Conversation, TurnResult
from .grounded import Engine
from .runtime import OUTPUT_DIR, load_backend, new_session
from .speech import SentenceChunker, clean_for_speech
from .synthesize import DEFAULT_VOICE, MAX_SPEECH_CHARS, Speaker, SpeakerUnavailable, encode_wav
from .transcribe import MAX_WAV_BYTES, SAMPLE_RATE, AudioError, Transcriber, read_wav

if TYPE_CHECKING:
    from .backend import LocalHFBackend

WEB_DIR = APP_DIR / "web"
MAX_REQUEST_CHARS = 4000  # Conversation answers 2,001-4,000 characters with a polite fallback
PUBLIC_RESULT_FIELDS = (
    "turn_index",
    "status",
    "answer",
    "speech_text",
    "voice_mode",
    "input_tokens",
    "generated_tokens",
    "dropped_oldest_pairs",
    "elapsed_seconds",
    "first_text_seconds",
    "grounded",
    "grounded_status",
    "grounded_mode",
    "source_cards",
    "route",
    "answers",
    "note",
    "sources",
    "passages",
)
SERVER_ANSWERS = ("modes", "s1", "plain")
MODES_UNAVAILABLE = "Sources mode is not available on this server."
HOLDING_SENTENCE = "Let me check the dialogues."  # spoken while a routed source answer is checked


class RevalidatedStaticFiles(StaticFiles):
    """The page's files, which browsers must re-check on every load (cheap: 304 when unchanged).

    Without this, browsers guess a cache lifetime and can keep running an old
    page against an updated server.
    """

    def file_response(self, *args: Any, **kwargs: Any) -> Response:
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


# ---------------------------------------------------------------- sessions
@dataclass
class Session:
    conv: Conversation
    last_used: float
    cancel: threading.Event | None = None  # present while a turn runs


class StoreFullError(RuntimeError):
    pass


class SessionStore:
    """Thread-safe session registry with idle expiry and a size limit."""

    def __init__(
        self,
        factory: Callable[[bool], Conversation],
        *,
        max_sessions: int = 50,
        idle_seconds: float = 3600.0,
        clock: Callable[[], float] = time.monotonic,
    ):
        if max_sessions < 1 or idle_seconds <= 0:
            raise ValueError("max_sessions must be >= 1 and idle_seconds > 0")
        self._factory = factory
        self._sessions: dict[str, Session] = {}
        self._lock = threading.Lock()
        self.max_sessions = max_sessions
        self.idle_seconds = idle_seconds
        self._clock = clock

    def __len__(self) -> int:
        with self._lock:
            return len(self._sessions)

    def create(self, voice: bool) -> tuple[str, Session]:
        with self._lock:
            self._evict_locked()
            if len(self._sessions) >= self.max_sessions:
                raise StoreFullError("Too many active conversations; please try again shortly.")
            session_id = secrets.token_urlsafe(16)
            session = Session(conv=self._factory(voice), last_used=self._clock())
            self._sessions[session_id] = session
            return session_id, session

    def get(self, session_id: str) -> Session:
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None:
                raise KeyError(session_id)
            session.last_used = self._clock()
            return session

    def begin_turn(self, session: Session) -> threading.Event | None:
        """Mark a turn as running; None if one is already running."""
        with self._lock:
            if session.cancel is not None:
                return None
            session.cancel = threading.Event()
            return session.cancel

    def end_turn(self, session: Session) -> None:
        with self._lock:
            session.cancel = None
            session.last_used = self._clock()

    def cancel(self, session: Session) -> bool:
        with self._lock:
            if session.cancel is None:
                return False
            session.cancel.set()
            return True

    def _evict_locked(self) -> None:
        now = self._clock()
        idle = [k for k, s in self._sessions.items() if s.cancel is None and now - s.last_used > self.idle_seconds]
        for key in idle:
            del self._sessions[key]
        if len(self._sessions) >= self.max_sessions:
            free = sorted((s.last_used, k) for k, s in self._sessions.items() if s.cancel is None)
            for _, key in free[: len(self._sessions) - self.max_sessions + 1]:
                del self._sessions[key]


# ------------------------------------------------------------ turn helpers
def unspoken_tail(streamed: str, pending: str, answer: str) -> str:
    """The part of the final `answer` that was not yet spoken during streaming.

    `streamed` is all text received and `pending` the chunker's unreturned
    rest, so the spoken part is the streamed text before `pending`. The final
    answer is the streamed text, or a prefix of it when cut at the token limit
    or by an interruption. Returns "" when the two cannot be aligned, so that
    nothing is spoken twice.
    """
    spoken = streamed[: len(streamed) - len(pending)].strip()
    if not spoken:
        return answer
    if not answer.startswith(spoken):
        return ""
    return answer[len(spoken) :].strip()


def public_result(result: TurnResult) -> dict[str, Any]:
    """Result fields for the browser (no raw text, no internal error details)."""
    data = {name: getattr(result, name) for name in PUBLIC_RESULT_FIELDS}
    data["is_answer"] = result.is_answer
    return data


def run_turn_events(
    conv: Conversation, text: str, cancel: threading.Event, emit: Callable[[dict[str, Any]], None]
) -> None:
    """Run one turn and emit stream events; blocking (call from a worker thread)."""
    chunker = SentenceChunker()
    received: list[str] = []

    def on_text(fragment: str) -> None:
        received.append(fragment)
        emit({"type": "text", "text": fragment})
        for sentence in chunker.feed(fragment):
            spoken = clean_for_speech(sentence)
            if spoken:
                emit({"type": "sentence", "text": spoken})

    def on_status(status: str) -> None:
        emit({"type": "status", "status": status})
        if status == "source":
            emit({"type": "sentence", "text": HOLDING_SENTENCE})

    result = conv.turn(text, on_text=on_text, cancel=cancel, on_status=on_status)
    if result.grounded:
        # Nothing was streamed: speak the checked answer (or the decline) sentence by sentence.
        if result.status != "CANCELLED":
            whole = SentenceChunker()
            for sentence in [*whole.feed(result.speech_text), *whole.flush()]:
                emit({"type": "sentence", "text": sentence})
        emit({"type": "done", **public_result(result)})
        return
    if not result.is_answer:
        tail = result.answer  # a fallback message: nothing of it was streamed
    elif result.status == "CANCELLED":
        tail = ""  # the listener interrupted; say nothing more
    else:
        tail = unspoken_tail("".join(received), chunker.pending, result.answer)
    spoken_tail = clean_for_speech(tail)
    if spoken_tail:
        emit({"type": "sentence", "text": spoken_tail})
    emit({"type": "done", **public_result(result)})


# -------------------------------------------------------------- the app
class SessionIn(BaseModel):
    voice: bool = True
    mode: Literal["conversation", "sources"] = "conversation"


class ModeIn(BaseModel):
    mode: Literal["conversation", "sources"]


class TurnIn(BaseModel):
    text: str = Field(max_length=MAX_REQUEST_CHARS)


class SpeechIn(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_SPEECH_CHARS)


class VoiceIn(BaseModel):
    on: bool


def create_app(
    backend: Backend,
    cfg: DemoConfig,
    *,
    log_dir: Path | None = None,
    max_sessions: int = 50,
    idle_seconds: float = 3600.0,
    web_dir: Path | None = WEB_DIR,
    transcriber: Transcriber | None = None,
    speaker: Speaker | None = None,
    grounded_engine: Engine | None = None,
    answers: str = "modes",
) -> FastAPI:
    """`answers` "modes" or "s1" needs `grounded_engine`; without one the server answers plainly."""
    if answers not in SERVER_ANSWERS:
        raise ValueError(f"Unknown answers {answers!r}; expected one of {SERVER_ANSWERS}")
    if grounded_engine is None:
        answers = "plain"

    def make_conversation(voice: bool) -> Conversation:
        conv = new_session(
            backend,
            cfg,
            log_dir or OUTPUT_DIR / "sessions",
            label="web",
            grounded_engine=grounded_engine,
            answers="s1" if answers == "s1" else "conversation",
        )
        conv.set_voice_mode(voice)
        return conv

    store = SessionStore(make_conversation, max_sessions=max_sessions, idle_seconds=idle_seconds)
    app = FastAPI(title="VideoAvatar voice demo", version=__version__, docs_url=None, redoc_url=None)
    app.state.store = store
    info = getattr(backend, "info", {})

    def session_or_404(session_id: str) -> Session:
        try:
            return store.get(session_id)
        except KeyError:
            raise HTTPException(404, "Unknown or expired session") from None

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ready",
            "version": __version__,
            "model_id": info.get("model_id", cfg.model_id),
            "model_revision": info.get("model_revision", cfg.model_revision),
            "device": info.get("device", "unknown"),
            "sessions": len(store),
            "speech_input": "local" if transcriber is not None else "browser",
            "speech_output": "local" if speaker is not None else "browser",
            "answers": answers,
            "sources": "available" if grounded_engine is not None else "unavailable",
            "source_works": list(grounded_engine.works) if grounded_engine is not None else [],
            "modes": ["conversation", "sources"] if answers == "modes" else [],
        }

    def check_mode(mode: str) -> None:
        if mode == "sources" and answers != "modes":
            raise HTTPException(409, MODES_UNAVAILABLE)

    @app.post("/api/sessions", status_code=201)
    async def create_session(body: SessionIn) -> dict[str, Any]:
        check_mode(body.mode)
        try:
            session_id, session = await asyncio.to_thread(store.create, body.voice)
        except StoreFullError as exc:
            raise HTTPException(503, str(exc)) from None
        if answers == "modes":
            session.conv.set_answers(body.mode)
        return {"session_id": session_id, "voice": session.conv.voice_mode, "answers": session.conv.answers}

    @app.post("/api/sessions/{session_id}/turn")
    async def turn(session_id: str, body: TurnIn) -> StreamingResponse:
        session = session_or_404(session_id)
        cancel = store.begin_turn(session)
        if cancel is None:
            raise HTTPException(409, "An answer is still running; cancel it first.")
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

        def emit(event: dict[str, Any] | None) -> None:
            with contextlib.suppress(RuntimeError):  # event loop closed (server shutting down)
                loop.call_soon_threadsafe(queue.put_nowait, event)

        def work() -> None:
            try:
                run_turn_events(session.conv, body.text, cancel, emit)
            except Exception:  # noqa: BLE001 - the stream must always end with "done"
                answer = FALLBACKS["MODEL_ERROR"]
                emit({"type": "sentence", "text": answer})
                emit({"type": "done", "status": "MODEL_ERROR", "answer": answer, "is_answer": False})
            finally:
                store.end_turn(session)
                emit(None)

        threading.Thread(target=work, name="turn", daemon=True).start()

        async def lines() -> AsyncIterator[str]:
            try:
                while (event := await queue.get()) is not None:
                    yield json.dumps(event, ensure_ascii=False) + "\n"
            finally:
                cancel.set()  # browser gone or stream finished: stop generation if still running

        return StreamingResponse(lines(), media_type="application/x-ndjson", headers={"Cache-Control": "no-store"})

    @app.post("/api/sessions/{session_id}/cancel")
    async def cancel_turn(session_id: str) -> dict[str, bool]:
        return {"cancelled": store.cancel(session_or_404(session_id))}

    @app.post("/api/sessions/{session_id}/voice")
    async def set_voice(session_id: str, body: VoiceIn) -> dict[str, bool]:
        session = session_or_404(session_id)
        session.conv.set_voice_mode(body.on)
        return {"voice": session.conv.voice_mode}

    @app.post("/api/sessions/{session_id}/mode")
    async def set_mode(session_id: str, body: ModeIn) -> dict[str, str]:
        session = session_or_404(session_id)
        check_mode(body.mode)
        if answers == "modes":
            session.conv.set_answers(body.mode)
        return {"answers": session.conv.answers}

    @app.post("/api/sessions/{session_id}/reset")
    async def reset(session_id: str) -> dict[str, bool]:
        session = session_or_404(session_id)
        store.cancel(session)  # a running answer stops at its next token
        await asyncio.to_thread(session.conv.reset)  # waits for that turn to end
        return {"ok": True}

    @app.post("/api/sessions/{session_id}/speech")
    async def speech(session_id: str, body: SpeechIn) -> Response:
        session_or_404(session_id)  # only pages with a live session may use the voice
        if speaker is None:
            raise HTTPException(503, "Socrates' voice is not available on this server.")
        try:
            audio = await asyncio.to_thread(speaker.synthesize, body.text)
        except Exception:  # noqa: BLE001 - never expose internals; the page falls back to the browser's voice
            raise HTTPException(500, "Speaking failed.") from None
        return Response(encode_wav(audio), media_type="audio/wav", headers={"Cache-Control": "no-store"})

    @app.post("/api/transcribe")
    async def transcribe(request: Request) -> dict[str, Any]:
        if transcriber is None:
            raise HTTPException(503, "Voice input is not available on this server. Please type.")
        declared = request.headers.get("content-length", "")
        if declared.isdigit() and int(declared) > MAX_WAV_BYTES:
            raise HTTPException(413, "The recording is too long. Please ask in under 30 seconds.")
        body = bytearray()
        async for chunk in request.stream():
            body += chunk
            if len(body) > MAX_WAV_BYTES:
                raise HTTPException(413, "The recording is too long. Please ask in under 30 seconds.")
        try:
            audio = read_wav(bytes(body))
        except AudioError as exc:
            raise HTTPException(422, str(exc)) from None
        t0 = time.monotonic()
        try:
            text = await asyncio.to_thread(transcriber.transcribe, audio)
        except Exception:  # noqa: BLE001 - never expose internals; the page offers typing
            raise HTTPException(500, "Voice input failed. Please try again or type.") from None
        return {
            "text": text,
            "audio_seconds": round(audio.size / SAMPLE_RATE, 2),
            "elapsed_seconds": round(time.monotonic() - t0, 3),
        }

    if web_dir is not None:
        app.mount("/", RevalidatedStaticFiles(directory=web_dir, html=True), name="web")
    return app


# ------------------------------------------------------------------ main
def warm_up(backend: Backend) -> None:
    """One tiny generation so the first real answer does not pay start-up costs."""
    backend.generate(backend.prepare("You are a helpful assistant.", [], "Say hello."), max_new_tokens=4)


def load_transcriber(backend: LocalHFBackend, cfg: DemoConfig) -> Transcriber | None:
    """Whisper on the language model's device, or None (with the reason) when it is not installed."""
    from .model_identity import SnapshotError
    from .transcribe import WHISPER_ID, WHISPER_REVISION, WhisperTranscriber

    print("Loading speech recognition …", flush=True)
    try:
        transcriber = WhisperTranscriber(cfg.hf_cache, backend.device, gpu_lock=backend.gpu_lock)
    except SnapshotError as exc:
        print(
            f"Voice input falls back to the browser: {exc}\n"
            f"To install it: hf download {WHISPER_ID} --revision {WHISPER_REVISION}",
            file=sys.stderr,
            flush=True,
        )
        return None
    transcriber.warm_up()
    return transcriber


def load_speaker(voice: str, cfg: DemoConfig) -> Speaker | None:
    """Kokoro on the CPU, or None (with the reason) when it is not installed."""
    from .synthesize import KokoroSpeaker

    print("Loading Socrates' voice …", flush=True)
    try:
        speaker = KokoroSpeaker(cfg.hf_cache, voice)
    except SpeakerUnavailable as exc:
        print(f"Spoken answers fall back to the browser's voices: {exc}", file=sys.stderr, flush=True)
        return None
    speaker.warm_up()
    return speaker


def load_grounded(backend: Backend, cfg: DemoConfig, policy: str) -> Engine | None:
    """The S1 system (Plato's texts), or None (with the reason) when it cannot be loaded."""
    from .grounded import GroundedEngine, GroundedUnavailable

    print(f"Loading Plato's texts (S1, grounded policy v1.1, {policy} checks) …", flush=True)
    try:
        return GroundedEngine(backend, cfg, policy=policy)
    except GroundedUnavailable as exc:
        print(f"Plato's texts are not available; answering plainly: {exc}", file=sys.stderr, flush=True)
        return None


def main(argv: list[str] | None = None) -> int:
    import uvicorn

    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--host", default="127.0.0.1", help="Default 127.0.0.1 (this computer only)")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--device", choices=["auto", "mps", "cuda", "cpu"])
    p.add_argument("--log-dir", type=Path, default=OUTPUT_DIR / "sessions")
    p.add_argument(
        "--speech-input",
        choices=["local", "browser"],
        default="local",
        help="local: Whisper on this computer (default); browser: the browser's own recognition",
    )
    p.add_argument(
        "--speech-output",
        choices=["local", "browser"],
        default="local",
        help="local: Kokoro voice on this computer (default); browser: the browser's built-in voices",
    )
    p.add_argument("--tts-voice", default=DEFAULT_VOICE, help=f"Kokoro voice (default {DEFAULT_VOICE}); see README")
    p.add_argument(
        "--answers",
        choices=list(SERVER_ANSWERS),
        default="modes",
        help=(
            "modes: the page switches between Conversation (plain answers) and Sources (source questions "
            "answered by S1 with corrected checks) (default); s1: every turn is the exact S1 system; "
            "plain: plain answers only"
        ),
    )
    a = p.parse_args(argv)
    cfg = DemoConfig().with_overrides(device=a.device)
    print("Loading model …", flush=True)
    backend = load_backend(cfg)
    warm_up(backend)
    transcriber = load_transcriber(backend, cfg) if a.speech_input == "local" else None
    speaker = load_speaker(a.tts_voice, cfg) if a.speech_output == "local" else None
    grounded_engine = None
    if a.answers != "plain":
        grounded_engine = load_grounded(backend, cfg, "exact" if a.answers == "s1" else "corrected")
    answers = a.answers if grounded_engine is not None else "plain"
    app = create_app(
        backend,
        cfg,
        log_dir=a.log_dir,
        transcriber=transcriber,
        speaker=speaker,
        grounded_engine=grounded_engine,
        answers=answers,
    )
    voice_input = "on this computer (Whisper)" if transcriber else "by the browser"
    voice_output = f"Kokoro {speaker.info['voice']}" if speaker else "the browser's voices"
    print(
        f"Ready on {backend.info['device']}; voice input {voice_input}; spoken answers with {voice_output}; "
        f"answers {answers}. Open http://{a.host}:{a.port}",
        flush=True,
    )
    uvicorn.run(app, host=a.host, port=a.port, log_level="warning", timeout_graceful_shutdown=3)
    return 0


if __name__ == "__main__":
    sys.exit(main())
