"""Local web server for the voice demo: the model is loaded once and shared by short sessions.

python -m avatar_demo.server                  # then open http://127.0.0.1:8000
python -m avatar_demo.server --port 8001
python -m avatar_demo.share                   # the same server with a public link (share.py)

API (JSON):
  GET  /api/health                            model and server state
  POST /api/sessions            {"voice": b, "mode": m}  -> {"session_id", "voice", "answers"}
  POST /api/sessions/{id}/turn  {"text": s}   -> stream of JSON lines (below)
  POST /api/sessions/{id}/cancel              stop the running answer
  POST /api/sessions/{id}/voice {"on": b}     switch voice mode (from the next turn)
  POST /api/sessions/{id}/mode  {"mode": m}   switch "conversation" / "sources" (from the next turn)
  POST /api/sessions/{id}/reset               new conversation in the same session
  POST /api/sessions/{id}/speech {"text": s} -> WAV audio of one sentence (Socrates' voice)
  POST /api/sessions/{id}/speech/timed {"text": s} -> {"wav_base64", "words", "wtimes", ...}
                                              the same audio with word and mouth-shape timings (face)
  POST /api/transcribe          WAV bytes     -> {"text", "audio_seconds", "elapsed_seconds"}

Voice input: the page records the microphone and uploads a WAV file (mono,
16-bit, 16 kHz, at most 30 s), transcribed on this computer by Whisper
(transcribe.py). `/api/health` reports "speech_input": "local" when that is
available, else "browser" (the page then uses the browser's own recognition).

Voice output: the page asks for each spoken sentence as a WAV file, made on
this computer by Kokoro (synthesize.py), and plays them in order.
`/api/health` reports "speech_output": "local" when that is available, else
"browser" (the page then uses the browser's built-in voices).

Crisis messages (--safety-check, added 2026-12-06): every turn is checked against a
list of first-person crisis phrases and, with "model" (default), also classified by
the loaded model (one short generation, about 0.35 s); a match gets the fixed
safety message instead of an answer (safety.py). `/api/health` reports "safety_check".

Face (--face, added 2026-12-06): when on and the 3D head file exists in the
page's folder, `/api/health` reports its path as "face" and the page shows a
talking head (TalkingHead, three.js) that plays each sentence with lip movement
from Kokoro's own word and phoneme timings (visemes.py). The page can turn the
face off; without it, or when the head cannot load, it plays the same audio as before.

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

Sources mode version (--sources, with answers "modes"). "v1" (default): S1 as
above. "v2": Sources mode v2 (sources_v2/, improvement I-1): hybrid retrieval
over turn windows, the turns around each passage, dialogue-act tags, and a
support check of each cited sentence; the frozen turn loop is kept.

Conversation mode version (--conversation). "v1" (default): the S0 prompt with
the voice rules, as above. "v2": Conversation mode v2 (socratic_v2/, improvement
I-2) with the move selector alone: each plain answer's prompt carries the move
chosen by rule and the one-question reminder. The commitment record is not used,
by the pre-registered decision of the I-2 protocol (experiments/i2_conversation).

Public link (--public, added 2026-12-09; public.py): only browsers that opened
/join/<key> get in, answers run one at a time with a short queue, a visitor's
reloads replace only their own conversations, and conversations are not
written to disk unless --public-log on. Normally started by share.py, which
also starts the tunnel. Without --public the server answers only requests
addressed to this computer, so a tunnel cannot expose it by mistake.

Turn stream, one JSON object per line:
  {"type": "status", "status": s}     a grounded turn has started (no text follows);
                                      s is "source" (sources mode) or "grounded" (answers "s1");
                                      "waiting": another visitor's answer runs first (public link)
  {"type": "ping"}                    nothing new for PING_SECONDS; keeps a tunnel from closing the stream
  {"type": "text", "text": ...}       generated text as it arrives (for the screen)
  {"type": "sentence", "text": ...}   a complete sentence without Markdown (for speech); the first one of a
                                      streamed answer may come in two parts, cut after a clause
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
import base64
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
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__, public
from .config import APP_DIR, DemoConfig
from .conversation import FALLBACKS, Backend, Conversation, TurnResult
from .grounded import Engine
from .runtime import OUTPUT_DIR, load_backend, new_session
from .speech import SentenceChunker, clean_for_speech
from .synthesize import DEFAULT_VOICE, MAX_SPEECH_CHARS, OUTPUT_RATE, Speaker, SpeakerUnavailable, encode_wav
from .transcribe import MAX_WAV_BYTES, SAMPLE_RATE, AudioError, Transcriber, read_wav
from .visemes import Timing

if TYPE_CHECKING:
    from .backend import LocalHFBackend
    from .socratic_v2.controller import SocraticController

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
SOURCES_VERSIONS = ("v1", "v2")
CONVERSATION_VERSIONS = ("v1", "v2")
MODES_UNAVAILABLE = "Sources mode is not available on this server."
FACE_MODEL = "avatars/socrates.glb"  # the talking head, inside the page's folder (README, "Face")
SAFETY_CHECKS = ("model", "phrases")  # crisis check (safety.py): phrases + the model's check, or phrases alone
HOLDING_SENTENCE = "Let me check the dialogues."  # spoken while a routed source answer is checked
FIRST_CLAUSE_CHARS = 20  # speech starts at the first clause this long; its sound covers making the rest (README)
PING_SECONDS = 10.0  # proxies close a silent connection (Cloudflare: about 100 s); a source answer can take 80 s
PUBLIC_KEY_FILE = OUTPUT_DIR / "public_link_key.txt"  # ignored by Git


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
    owner: str | None = None  # the visitor (public link)


class StoreFullError(RuntimeError):
    pass


class SessionStore:
    """Thread-safe session registry with idle expiry and a size limit.

    `max_per_owner` limits one visitor's sessions: a new one replaces their own
    oldest idle one. `protected_seconds`: when the registry is full, sessions
    used this recently are kept and the new one is refused.
    """

    def __init__(
        self,
        factory: Callable[[bool], Conversation],
        *,
        max_sessions: int = 50,
        idle_seconds: float = 3600.0,
        max_per_owner: int | None = None,
        protected_seconds: float = 0.0,
        clock: Callable[[], float] = time.monotonic,
    ):
        if max_sessions < 1 or idle_seconds <= 0:
            raise ValueError("max_sessions must be >= 1 and idle_seconds > 0")
        self._factory = factory
        self._sessions: dict[str, Session] = {}
        self._lock = threading.Lock()
        self.max_sessions = max_sessions
        self.idle_seconds = idle_seconds
        self.max_per_owner = max_per_owner
        self.protected_seconds = protected_seconds
        self._clock = clock

    def __len__(self) -> int:
        with self._lock:
            return len(self._sessions)

    def create(self, voice: bool, owner: str | None = None) -> tuple[str, Session]:
        with self._lock:
            self._evict_own_locked(owner)
            self._evict_locked()
            if len(self._sessions) >= self.max_sessions:
                raise StoreFullError("Too many active conversations; please try again shortly.")
            session_id = secrets.token_urlsafe(16)
            session = Session(conv=self._factory(voice), last_used=self._clock(), owner=owner)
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

    def _evict_own_locked(self, owner: str | None) -> None:
        if owner is None or self.max_per_owner is None:
            return
        own = [(s.last_used, k) for k, s in self._sessions.items() if s.owner == owner]
        excess = len(own) - self.max_per_owner + 1
        free = sorted(entry for entry in own if self._sessions[entry[1]].cancel is None)
        if excess > len(free):
            raise StoreFullError("You have too many answers running. Please close another tab first.")
        for _, key in free[: max(excess, 0)]:
            del self._sessions[key]

    def _evict_locked(self) -> None:
        now = self._clock()
        idle = [k for k, s in self._sessions.items() if s.cancel is None and now - s.last_used > self.idle_seconds]
        for key in idle:
            del self._sessions[key]
        if len(self._sessions) >= self.max_sessions:
            free = sorted(
                (s.last_used, k)
                for k, s in self._sessions.items()
                if s.cancel is None and now - s.last_used >= self.protected_seconds
            )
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
    chunker = SentenceChunker(first_clause_chars=FIRST_CLAUSE_CHARS)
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
        tail = result.speech_text or result.answer  # a fallback or safety message: nothing of it was streamed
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
    controllers: Callable[[], SocraticController] | None = None,
    face: str | None = None,
    safety_check: str = "phrases",
    repeat_guard: bool = False,
    public_key: str | None = None,
    public_hosts: tuple[str, ...] = (),
    keep_log: bool = True,
) -> FastAPI:
    """`answers` "modes" or "s1" needs `grounded_engine`; without one the server answers plainly.

    `controllers` (Conversation mode v2) gives each new session its own controller.
    `face` is the head model's path inside `web_dir`; it is offered only when the file exists.
    `safety_check` "model" adds the model's own crisis check to the phrase list (safety.py).
    `repeat_guard` turns on Conversation.repeat_guard for spoken answers (docs/qa/v1_1/repetition).
    `public_key` turns on the public link's rules (public.py); it is the key in the link.
    `public_hosts` are further host names it answers to (a fixed Tailscale name, share.py).
    `keep_log` False writes no conversation to disk.
    """
    if safety_check not in SAFETY_CHECKS:
        raise ValueError(f"Unknown safety_check {safety_check!r}; expected one of {SAFETY_CHECKS}")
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
            controller=controllers() if controllers is not None else None,
            repeat_guard=repeat_guard,
            keep_log=keep_log,
        )
        conv.set_voice_mode(voice)
        conv.model_safety_check = safety_check == "model"
        return conv

    if face is not None and (web_dir is None or not (web_dir / face).is_file()):
        face = None
    is_public = public_key is not None
    store = SessionStore(
        make_conversation,
        max_sessions=min(max_sessions, public.MAX_SESSIONS) if is_public else max_sessions,
        idle_seconds=idle_seconds,
        max_per_owner=public.MAX_SESSIONS_PER_VISITOR if is_public else None,
        protected_seconds=public.PROTECTED_SECONDS if is_public else 0.0,
    )
    turns = public.TurnQueue() if is_public else None
    app = FastAPI(title="VideoAvatar voice demo", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)
    if public_key is not None:
        index = web_dir / "index.html" if web_dir is not None else None
        page = index.read_text(encoding="utf-8") if index is not None and index.is_file() else ""
        app.add_middleware(public.PublicGate, key=public_key, page=page, hosts=(*public.TUNNEL_HOSTS, *public_hosts))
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
            "conversation": "v2" if controllers is not None else "v1",
            "face": face if speaker is not None else None,  # lip movement needs Socrates' voice
            "safety_check": safety_check,
            "public": is_public,
            "conversations_saved": keep_log,
        }

    def check_mode(mode: str) -> None:
        if mode == "sources" and answers != "modes":
            raise HTTPException(409, MODES_UNAVAILABLE)

    @app.post("/api/sessions", status_code=201)
    async def create_session(body: SessionIn, request: Request) -> dict[str, Any]:
        check_mode(body.mode)
        try:
            session_id, session = await asyncio.to_thread(
                store.create, body.voice, getattr(request.state, public.VISITOR, None)
            )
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
        ticket = turns.reserve() if turns is not None else None
        if turns is not None and ticket is None:
            store.end_turn(session)
            raise HTTPException(503, public.QUEUE_FULL)
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

        def emit(event: dict[str, Any] | None) -> None:
            with contextlib.suppress(RuntimeError):  # event loop closed (server shutting down)
                loop.call_soon_threadsafe(queue.put_nowait, event)

        def work() -> None:
            try:
                waiting = {"type": "status", "status": "waiting"}
                if turns is not None and ticket is not None and not turns.wait(ticket, cancel, lambda: emit(waiting)):
                    emit({"type": "done", "status": "CANCELLED", "answer": "", "is_answer": False})
                    return
                run_turn_events(session.conv, body.text, cancel, emit)
            except Exception:  # noqa: BLE001 - the stream must always end with "done"
                answer = FALLBACKS["MODEL_ERROR"]
                emit({"type": "sentence", "text": answer})
                emit({"type": "done", "status": "MODEL_ERROR", "answer": answer, "is_answer": False})
            finally:
                if turns is not None and ticket is not None:
                    turns.release(ticket)
                store.end_turn(session)
                emit(None)

        threading.Thread(target=work, name="turn", daemon=True).start()

        async def lines() -> AsyncIterator[str]:
            try:
                while True:
                    try:
                        event = await asyncio.wait_for(queue.get(), PING_SECONDS)
                    except TimeoutError:
                        event = {"type": "ping"}
                    if event is None:
                        break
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

    @app.post("/api/sessions/{session_id}/speech/timed")
    async def speech_timed(session_id: str, body: SpeechIn) -> JSONResponse:
        session_or_404(session_id)
        if speaker is None:
            raise HTTPException(503, "Socrates' voice is not available on this server.")
        timed = getattr(speaker, "synthesize_timed", None)
        try:
            if timed is not None:
                audio, timing = await asyncio.to_thread(timed, body.text)
            else:  # a voice without timings: the page estimates them from the words
                audio, timing = await asyncio.to_thread(speaker.synthesize, body.text), Timing()
        except Exception:  # noqa: BLE001 - never expose internals; the page falls back to the browser's voice
            raise HTTPException(500, "Speaking failed.") from None
        payload = {
            "wav_base64": base64.b64encode(encode_wav(audio)).decode("ascii"),
            "seconds": round(audio.size / OUTPUT_RATE, 3),
            **timing.as_dict(),
        }
        return JSONResponse(payload, headers={"Cache-Control": "no-store"})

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


def load_grounded(backend: Backend, cfg: DemoConfig, policy: str, sources: str = "v1") -> Engine | None:
    """The S1 system (Plato's texts), or None (with the reason) when it cannot be loaded.

    `sources` "v2" loads Sources mode v2 (sources_v2/) with the corrected checks instead of S1.
    """
    from .grounded import GroundedEngine, GroundedUnavailable
    from .sources_v2.models import ModelError

    if sources not in SOURCES_VERSIONS:
        raise ValueError(f"Unknown sources version {sources!r}; expected one of {SOURCES_VERSIONS}")
    try:
        if sources == "v2":
            if policy != "corrected":
                raise ValueError("Sources mode v2 runs with the corrected checks only")
            from .sources_v2.engine import SourcesV2Engine

            print("Loading Plato's texts (Sources mode v2: hybrid retrieval, support check) …", flush=True)
            return SourcesV2Engine(backend, cfg)
        print(f"Loading Plato's texts (S1, grounded policy v1.1, {policy} checks) …", flush=True)
        return GroundedEngine(backend, cfg, policy=policy)
    except (GroundedUnavailable, ModelError, OSError) as exc:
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
    p.add_argument(
        "--sources",
        choices=list(SOURCES_VERSIONS),
        default="v1",
        help="Sources mode version with --answers modes: v1 (S1, default) or v2 (improvement I-1)",
    )
    p.add_argument(
        "--conversation",
        choices=list(CONVERSATION_VERSIONS),
        default="v1",
        help="Conversation mode version: v1 (S0 prompt and voice rules, default) or v2 (improvement I-2)",
    )
    p.add_argument(
        "--face",
        choices=["on", "off"],
        default="on",
        help=f"on: show the talking head when {FACE_MODEL} exists in the page's folder (default); off: voice only",
    )
    p.add_argument(
        "--safety-check",
        choices=list(SAFETY_CHECKS),
        default="model",
        help="Crisis messages: phrases and the model's own check (model, default) or the phrase list alone",
    )
    p.add_argument(
        "--repeat-guard",
        choices=["on", "off"],
        default="off",
        help="Spoken answers: block long word-for-word copies of earlier answers and name the last questions",
    )
    p.add_argument(
        "--public",
        action="store_true",
        help="Rules for a public link (public.py): the link's key, one answer at a time, no saved conversations",
    )
    p.add_argument(
        "--public-log",
        choices=["on", "off"],
        default="off",
        help="With --public: also save the text of conversations in --log-dir; the page then says so (default off)",
    )
    p.add_argument(
        "--public-host",
        action="append",
        default=[],
        type=public.host_name,
        help="With --public: also answer to this exact host name (the fixed Tailscale address; share.py sets it)",
    )
    a = p.parse_args(argv)
    if a.sources == "v2" and a.answers != "modes":
        p.error("--sources v2 needs --answers modes")
    public_key = public.load_or_create_key(PUBLIC_KEY_FILE) if a.public else None
    cfg = DemoConfig().with_overrides(device=a.device)
    print("Loading model …", flush=True)
    backend = load_backend(cfg)
    warm_up(backend)
    transcriber = load_transcriber(backend, cfg) if a.speech_input == "local" else None
    speaker = load_speaker(a.tts_voice, cfg) if a.speech_output == "local" else None
    grounded_engine = None
    if a.answers != "plain":
        grounded_engine = load_grounded(backend, cfg, "exact" if a.answers == "s1" else "corrected", a.sources)
    answers = a.answers if grounded_engine is not None else "plain"
    controllers = None
    if a.conversation == "v2":
        from .socratic_v2.controller import ControllerFactory

        controllers = ControllerFactory(backend, cfg.hf_cache, record=False)  # I-2 protocol, section 6
    app = create_app(
        backend,
        cfg,
        log_dir=a.log_dir,
        transcriber=transcriber,
        speaker=speaker,
        grounded_engine=grounded_engine,
        answers=answers,
        controllers=controllers,
        face=FACE_MODEL if a.face == "on" else None,
        safety_check=a.safety_check,
        repeat_guard=a.repeat_guard == "on",
        public_key=public_key,
        public_hosts=tuple(a.public_host),
        keep_log=not a.public or a.public_log == "on",
    )
    if public_key is None and a.host in public.LOCAL_HOSTS:
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(public.LOCAL_HOSTS))
    join = f"/join/{public_key}" if public_key else ""
    voice_input = "on this computer (Whisper)" if transcriber else "by the browser"
    voice_output = f"Kokoro {speaker.info['voice']}" if speaker else "the browser's voices"
    print(
        f"Ready on {backend.info['device']}; voice input {voice_input}; spoken answers with {voice_output}; "
        f"answers {answers}; conversation {a.conversation}. Open http://{a.host}:{a.port}{join}",
        flush=True,
    )
    uvicorn.run(app, host=a.host, port=a.port, log_level="warning", timeout_graceful_shutdown=3)
    return 0


if __name__ == "__main__":
    sys.exit(main())
