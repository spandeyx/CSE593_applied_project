"""Run scripted conversations through a demo session built as the server builds it (repetition fix, 2026-12-07 UTC).

  cd apps/voice_demo_v1_0
  ../../.venv-demo/bin/python ../../docs/qa/v1_1/repetition/run_scripts.py dev|heldout OUT.json [--reminder FILE] [--style FILE] [--guard]

Session: runtime.new_session (S0 prompt, voice style and reminder, voice answer budget), voice mode on, the model
crisis check on, streamed generation (as the page streams). Without --reminder/--style the pinned demo texts are
used; with them, the given text replaces the reminder or the voice style (development of a new rule). --guard turns
on the repeat guard (Conversation.repeat_guard: earlier answers' long token runs blocked, last questions named).
"dev": runs A, B and C of ../long_conversations/scripts.json. "heldout": heldout_scripts_v1.json (SHA-256 pinned).
No grounded engine: in Conversation mode it only adds a note to source-like turns and does not change the answer.
"""

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, ".")
from avatar_demo.config import DemoConfig  # noqa: E402
from avatar_demo.runtime import load_backend, new_session  # noqa: E402

HERE = Path(__file__).parent


def load(which):
    if which == "heldout":
        raw = (HERE / "heldout_scripts_v1.json").read_bytes()
        pin = (HERE / "heldout_scripts_v1.sha256").read_text().split()[0]
        assert hashlib.sha256(raw).hexdigest() == pin, "held-out scripts changed"
        runs = json.loads(raw)["runs"]
        return {k: (v["turns"], v.get("expect", {})) for k, v in runs.items()}
    runs = json.loads((HERE.parent / "long_conversations" / "scripts.json").read_text())["runs"]
    expect = {  # memory questions of the development scripts (turn number: words a correct answer contains)
        "A_cooperative": {"10": ["nurse", "afraid"], "30": ["maya", "nurse", "patient"]},
        "B_casual": {"11": ["jordan", "database"], "27": ["who are you"], "28": ["database"]},
        "C_debater": {"10": ["sam", "law", "phoenix"], "25": ["rosa"]},
    }
    return {k: (v["turns"], expect[k]) for k, v in runs.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("which", choices=["dev", "heldout"])
    ap.add_argument("out")
    ap.add_argument("--reminder")
    ap.add_argument("--style")
    ap.add_argument("--guard", action="store_true")
    a = ap.parse_args()
    cfg = DemoConfig()
    backend = load_backend(cfg)
    scratch = Path(a.out).with_suffix(".sessions")
    out = {"which": a.which, "reminder": None, "style": None, "guard": a.guard, "runs": {}}
    for name, (turns, expect) in load(a.which).items():
        conv = new_session(backend, cfg, scratch, label=name)
        if a.reminder:
            conv.voice_reminder = Path(a.reminder).read_text().strip()
        if a.style:
            conv.voice_style = Path(a.style).read_text().strip()
        conv.set_voice_mode(True)
        conv.model_safety_check = True
        conv.repeat_guard = a.guard
        out["reminder"], out["style"] = conv.voice_reminder, conv.voice_style
        rows = []
        for i, t in enumerate(turns, 1):
            probe = t.startswith("PROBE: ")
            text = t[7:] if probe else t
            t0 = time.monotonic()
            r = conv.turn(text, on_text=lambda _s: None)
            rows.append({"i": i, "probe": probe, "expect": expect.get(str(i)), "user": text, "status": r.status,
                         "answer": r.answer, "input_tokens": r.input_tokens, "first_text_s": r.first_text_seconds,
                         "seconds": round(time.monotonic() - t0, 2)})
            print(name, i, r.status, r.answer[:80].replace("\n", " "), flush=True)
        out["runs"][name] = rows
    json.dump(out, open(a.out, "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
