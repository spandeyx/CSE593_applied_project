"""Measure answer style with voice mode off and on, on the same scripted conversation.

python -m avatar_demo.style_check
python -m avatar_demo.style_check --script tests/fixtures/ten_turns.json --modes voice

Each mode runs the whole script in a fresh session. Decoding is greedy, so the
results repeat on the same machine. Answers are streamed exactly as the voice
page streams them; "first sentence" is the time from the start of the turn
until the first complete sentence is available for speech. Results (including
the answers) are written as JSON and Markdown to runtime_outputs/style_checks/.

These are development measurements on a development script, not research
evidence.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
from pathlib import Path
from typing import Any

from .config import APP_DIR, SYSTEM_PROMPT_SHA256, VOICE_REMINDER_SHA256, VOICE_STYLE_SHA256, DemoConfig
from .conversation import Conversation
from .runtime import OUTPUT_DIR, load_backend, new_session, stamp
from .speech import SentenceChunker

DEFAULT_SCRIPT = APP_DIR / "tests" / "fixtures" / "voice_style_turns.json"
MODES = ("text", "voice")

_CLOSERS = '"”’)\\]'  # noqa: RUF001 - curly quotes are intentional
_SENTENCE_END = re.compile(rf"[.!?…]+[{_CLOSERS}]*(?=\s|$)")
_QUESTION_END = re.compile(rf"\?[{_CLOSERS}]*(?=\s|$)")
# List items, bold, single-asterisk italics and headings.
_MARKDOWN = re.compile(r"^\s*(?:[-*•+]|\d+[.)])\s|\*\*|(?<![\w*])\*[^\s*][^*\n]*\*(?!\*)|^\s{0,3}#", re.M)


def answer_metrics(answer: str) -> dict[str, Any]:
    """Length and form of one answer (pure function)."""
    stripped = answer.rstrip().rstrip(_CLOSERS.replace("\\", ""))
    return {
        "words": len(answer.split()),
        "sentences": len(_SENTENCE_END.findall(answer)),
        "questions": len(_QUESTION_END.findall(answer)),
        "ends_with_question": stripped.endswith("?"),
        "markdown": bool(_MARKDOWN.search(answer)),
    }


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate per-turn rows of one mode."""
    answered = [r for r in rows if r["status"] in ("OK", "LIMIT")]

    def median(key: str) -> float | None:
        values = [r[key] for r in answered if r.get(key) is not None]
        return round(statistics.median(values), 2) if values else None

    return {
        "turns": len(rows),
        "answered": len(answered),
        "median_words": median("words"),
        "max_words": max((r["words"] for r in answered), default=None),
        "median_questions": median("questions"),
        "answers_with_at_most_one_question": sum(r["questions"] <= 1 for r in answered),
        "answers_ending_with_question": sum(r["ends_with_question"] for r in answered),
        "answers_with_markdown": sum(r["markdown"] for r in answered),
        "limit_truncated": sum(r["status"] == "LIMIT" for r in answered),
        "median_generated_tokens": median("generated_tokens"),
        "median_first_sentence_seconds": median("first_sentence_seconds"),
        "median_total_seconds": median("total_seconds"),
    }


def run_turn_measured(conv: Conversation, text: str) -> dict[str, Any]:
    chunker = SentenceChunker()
    first_sentence: list[float] = []
    t0 = time.monotonic()

    def on_text(fragment: str) -> None:
        if not first_sentence and chunker.feed(fragment):
            first_sentence.append(time.monotonic() - t0)

    r = conv.turn(text, on_text=on_text)
    total = time.monotonic() - t0
    if not first_sentence and r.answer:
        first_sentence.append(total)  # a single short sentence is only complete at the end
    return {
        "turn": r.turn_index,
        "user": text,
        "status": r.status,
        "answer": r.answer,
        "generated_tokens": r.generated_tokens,
        "input_tokens": r.input_tokens,
        "first_sentence_seconds": round(first_sentence[0], 2) if first_sentence else None,
        "total_seconds": round(total, 2),
        **answer_metrics(r.answer),
    }


def markdown_report(result: dict[str, Any]) -> str:
    keys = list(next(iter(result["summary"].values())).keys())
    modes = list(result["summary"])
    lines = [
        f"# Style check {result['time']}",
        "",
        f"Script: `{result['script']}`; device {result['device']}; voice style `{VOICE_STYLE_SHA256[:12]}`, "
        f"reminder `{VOICE_REMINDER_SHA256[:12]}`.",
        "",
        "| Measure | " + " | ".join(modes) + " |",
        "|---|" + "---|" * len(modes),
    ]
    lines += [f"| {k} | " + " | ".join(str(result["summary"][m][k]) for m in modes) + " |" for k in keys]
    for mode in modes:
        lines += ["", f"## {mode}", ""]
        for row in result["rows"][mode]:
            lines += [
                f"**{row['turn']}. {row['user']}**",
                "",
                *(f"> {line}" for line in (row["answer"] or "(no answer)").splitlines()),
                "",
                f"`{row['status']}, {row['words']} words, {row['questions']} questions, "
                f"first sentence {row['first_sentence_seconds']} s, total {row['total_seconds']} s`",
                "",
            ]
    return "\n".join(lines) + "\n"


def output_paths(out_dir: Path, script: Path, time_stamp: str) -> tuple[Path, Path]:
    """JSON and Markdown paths; safe for script names that contain dots."""
    base = f"style_check_{script.stem}_{time_stamp}"
    return out_dir / f"{base}.json", out_dir / f"{base}.md"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--script", type=Path, default=DEFAULT_SCRIPT, help="JSON list of user turns")
    p.add_argument("--modes", nargs="+", choices=MODES, default=list(MODES))
    p.add_argument("--device", choices=["auto", "mps", "cuda", "cpu"])
    p.add_argument("--out-dir", type=Path, default=OUTPUT_DIR / "style_checks")
    a = p.parse_args(argv)
    turns = json.loads(a.script.read_text(encoding="utf-8"))
    if not (isinstance(turns, list) and turns and all(isinstance(t, str) for t in turns)):
        p.error("--script must be a non-empty JSON list of strings")
    modes = list(dict.fromkeys(a.modes))  # each mode once, in the given order
    cfg = DemoConfig().with_overrides(device=a.device)
    print("Loading model …", flush=True)
    backend = load_backend(cfg)
    rows: dict[str, list[dict[str, Any]]] = {}
    for mode in modes:
        conv = new_session(backend, cfg, a.out_dir / "sessions", label=f"style_{mode}")
        conv.set_voice_mode(mode == "voice")
        rows[mode] = []
        for i, text in enumerate(turns, 1):
            row = run_turn_measured(conv, text)
            rows[mode].append(row)
            print(
                f"[{mode} {i}/{len(turns)}] {row['status']} {row['words']} words, {row['questions']} questions, "
                f"first sentence {row['first_sentence_seconds']} s, total {row['total_seconds']} s",
                flush=True,
            )
    result = {
        "time": stamp(),
        "script": str(a.script),
        "device": backend.info["device"],
        "model_revision": cfg.model_revision,
        "system_prompt_sha256": SYSTEM_PROMPT_SHA256,
        "voice_style_sha256": VOICE_STYLE_SHA256,
        "voice_reminder_sha256": VOICE_REMINDER_SHA256,
        "text_max_new_tokens": cfg.max_new_tokens,
        "voice_max_new_tokens": cfg.voice_max_new_tokens,
        "summary": {mode: summarize(r) for mode, r in rows.items()},
        "rows": rows,
    }
    a.out_dir.mkdir(parents=True, exist_ok=True)
    json_path, md_path = output_paths(a.out_dir, a.script, result["time"])
    json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    report = markdown_report(result)
    md_path.write_text(report, encoding="utf-8")
    print("\n" + report.split("\n## ")[0], flush=True)
    print(f"Wrote {json_path} and {md_path.name}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
