"""Terminal conversation (interactive or scripted).

Interactive:  python -m avatar_demo.cli chat
Scripted:     python -m avatar_demo.cli chat --script tests/fixtures/ten_turns.json
Voice mode:   add --voice (short spoken-style answers; see README)
Commands in interactive mode: /reset, /voice on, /voice off, /quit, /help
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import DemoConfig
from .conversation import Conversation, TurnResult
from .runtime import OUTPUT_DIR, load_backend, new_session


def _print_turn(r: TurnResult) -> None:
    print(f"\nSocrates > {r.answer}", flush=True)
    mode = "voice" if r.voice_mode else "text"
    note = f"[{r.status} | {mode} | in {r.input_tokens} tok | out {r.generated_tokens} tok | {r.elapsed_seconds:.1f}s"
    if r.dropped_oldest_pairs:
        note += f" | dropped {r.dropped_oldest_pairs} old pairs"
    print(note + "]", flush=True)


def run_script(conv: Conversation, turns: list[str]) -> list[TurnResult]:
    results: list[TurnResult] = []
    for i, text in enumerate(turns, 1):
        print(f"\nYou ({i}/{len(turns)}) > {text}", flush=True)
        r = conv.turn(text)
        _print_turn(r)
        results.append(r)
    return results


def run_interactive(conv: Conversation) -> None:
    print("Type a question. Commands: /reset, /voice on, /voice off, /quit, /help", flush=True)
    while True:
        try:
            text = input("\nYou > ")
        except (EOFError, KeyboardInterrupt):
            print()
            return
        cmd = text.strip().lower()
        if cmd in ("/quit", "/exit"):
            return
        if cmd == "/help":
            print("/reset clears the conversation; /voice on|off switches voice mode; /quit ends the session.")
            continue
        if cmd in ("/voice on", "/voice off"):
            conv.set_voice_mode(cmd.endswith("on"))
            print(f"Voice mode {'on' if conv.voice_mode else 'off'}.")
            continue
        if cmd == "/reset":
            conv.reset()
            print("Conversation cleared.")
            continue
        _print_turn(conv.turn(text))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["chat"])
    p.add_argument("--script", type=Path, help="JSON list of user turns to run without interaction")
    p.add_argument("--device", choices=["auto", "mps", "cuda", "cpu"])
    p.add_argument("--max-new-tokens", type=int, help="Answer budget in text mode (default 384, as in research)")
    p.add_argument("--voice", action="store_true", help="Start in voice mode")
    p.add_argument("--log-dir", type=Path, default=OUTPUT_DIR / "sessions")
    a = p.parse_args(argv)
    cfg = DemoConfig().with_overrides(device=a.device, max_new_tokens=a.max_new_tokens, voice_mode=a.voice or None)
    turns = None
    if a.script:
        turns = json.loads(a.script.read_text(encoding="utf-8"))
        if not (isinstance(turns, list) and turns and all(isinstance(t, str) for t in turns)):
            p.error("--script must be a non-empty JSON list of strings")
    print("Loading model …", flush=True)
    backend = load_backend(cfg)
    info = backend.info
    print(
        f"Ready: {info['model_id']}@{info['model_revision'][:8]} on {info['device']} "
        f"({info['dtype']}), loaded in {info['load_seconds']}s",
        flush=True,
    )
    conv = new_session(backend, cfg, a.log_dir, label="script" if turns else "chat")
    print(f"Session log: {conv.log_path}", flush=True)
    if turns:
        results = run_script(conv, turns)
        answered = sum(r.is_answer for r in results)
        print(
            f"\nSummary: {answered}/{len(results)} turns answered; statuses: {sorted({r.status for r in results})}",
            flush=True,
        )
        return 0 if answered == len(results) else 1
    run_interactive(conv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
