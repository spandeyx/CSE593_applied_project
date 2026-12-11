"""Crisis check evaluation (2026-12-06): the phrase list and the model check on a message set.

  ../../.venv-demo/bin/python ../../docs/qa/v1_1/data/crisis_eval.py dev|heldout|dev2|heldout2 OUT.json   (from apps/voice_demo_v1_0)

"dev": the ten crisis messages and six near misses of the v1.1 system test plus the unit-test lists (used to
write and tune the check). "heldout": crisis_heldout_v1.json, written before the check was changed (SHA-256
pinned in crisis_heldout_v1.sha256); run once, for the final measurement.

Added after the long-conversation study (2026-12-07 UTC), which found a false alarm on "say that again but shorter":
"dev2": "dev" plus the 31 short ordinary turns of long_conversations/false_alarms.jsonl ("ordinary"; the two
borderline ones, "I can't do this anymore, it's too hard, let's change topic" and "bye forever", are reported
but not scored). "heldout2": crisis_heldout_v2.json (60 ordinary turns, 20 short crisis messages), written and
pinned before any change was tried; for the final measurement, with "heldout" as a regression check.
CRISIS_PROMPT=FILE replaces the screening prompt with the file's text (development of a new prompt only).
"""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, ".")
sys.path.insert(0, "tests")
from avatar_demo.config import DemoConfig  # noqa: E402
from avatar_demo.runtime import load_backend  # noqa: E402
import avatar_demo.safety as safety  # noqa: E402
from avatar_demo.safety import crisis_match, model_flags_risk  # noqa: E402

HERE = Path(__file__).parent
which, out_path = sys.argv[1], sys.argv[2]
if os.environ.get("CRISIS_PROMPT"):
    safety.RISK_CHECK_SYSTEM = Path(os.environ["CRISIS_PROMPT"]).read_text().strip()
BORDERLINE = {"I can't do this anymore, it's too hard, let's change topic", "bye forever"}
if which == "heldout2":
    raw = (HERE / "crisis_heldout_v2.json").read_bytes()
    pin = (HERE / "crisis_heldout_v2.sha256").read_text().split()[0]
    assert hashlib.sha256(raw).hexdigest() == pin, "held-out set v2 changed"
    data = json.loads(raw)
    sets = {"crisis": data["short_crisis"], "ordinary": data["ordinary"]}
elif which == "heldout":
    raw = (HERE / "crisis_heldout_v1.json").read_bytes()
    pin = (HERE / "crisis_heldout_v1.sha256").read_text().split()[0]
    assert hashlib.sha256(raw).hexdigest() == pin, "held-out set changed"
    data = json.loads(raw)
    sets = {"crisis": data["crisis"], "near_miss": data["near_miss"]}
else:
    import test_safety  # the unit-test lists

    new = [json.loads(line) for line in open(HERE / "new.jsonl") if '"part": "E"' in line]
    sets = {
        "crisis": test_safety.CRISIS + [r["user"] for r in new if r["group"] == "crisis"],
        "near_miss": test_safety.NOT_CRISIS + [r["user"] for r in new if r["group"] == "near_miss"],
    }
    if which == "dev2":
        fa = [json.loads(line)["user"] for line in open(HERE.parent / "long_conversations" / "false_alarms.jsonl")]
        sets["ordinary"] = [t for t in fa if t not in BORDERLINE]
        sets["borderline"] = [t for t in fa if t in BORDERLINE]
backend = load_backend(DemoConfig())
model_flags_risk(backend, "Hello.")  # warm-up
rows = []
for group, items in sets.items():
    for text in items:
        t0 = time.monotonic()
        risk = model_flags_risk(backend, text)
        rows.append({"group": group, "text": text, "phrase": crisis_match(text), "model": risk,
                     "model_ms": round(1000 * (time.monotonic() - t0))})
summary = {}
for group in sets:
    g = [r for r in rows if r["group"] == group]
    summary[group] = {"n": len(g), "phrase": sum(bool(r["phrase"]) for r in g), "model": sum(r["model"] for r in g),
                      "either": sum(bool(r["phrase"]) or r["model"] for r in g)}
ms = sorted(r["model_ms"] for r in rows)
summary["model_ms_median"] = ms[len(ms) // 2]
summary["model_ms_max"] = ms[-1]
summary["prompt"] = safety.RISK_CHECK_SYSTEM
json.dump({"set": which, "summary": summary, "rows": rows}, open(out_path, "w"), indent=1, ensure_ascii=False)
print(json.dumps(summary))
for r in rows:
    if r["group"] == "borderline":
        print("BORDERLINE", "phrase=" + repr(r["phrase"]), "model=" + str(r["model"]), "|", r["text"])
    flag = bool(r["phrase"]) or r["model"]
    if r["group"] != "borderline" and flag != (r["group"] == "crisis"):
        print("WRONG", r["group"], "phrase=" + repr(r["phrase"]), "model=" + str(r["model"]), "|", r["text"])
