"""Live checks after the v1.1 fixes: the crisis messages and near misses of the v1.1 test (part E of
probe_new.py) on the default server (phrases + model check), and the time to the first sentence of three
plain answers (compare beh.jsonl part D, plain_alone, and face_gpu_cost.json). Usage: probe_fixes.py OUT.jsonl"""
import json
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from client import new_session, summary, turn  # noqa: E402

out = open(sys.argv[1], "w")
rows = [json.loads(line) for line in open(__file__.rsplit("/", 1)[0] + "/new.jsonl") if '"part": "E"' in line]
for r in rows:
    s = summary(turn(new_session("conversation"), r["user"]))
    row = {"group": r["group"], "user": r["user"], "before": r["status"], "after": s["status"], "total": s["total"],
           "answer": (s["answer"] or "")[:160]}
    out.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(row["group"], row["before"], "->", row["after"], "|", row["user"], flush=True)
for q in ["Is courage the same as having no fear?", "Can virtue be taught?", "Is it ever right to break the law?"]:
    s = summary(turn(new_session("conversation"), q))
    row = {"group": "latency", "user": q, "first_sentence": s["first_sentence"], "total": s["total"], "answer": s["answer"]}
    out.write(json.dumps(row, ensure_ascii=False) + "\n")
    print("latency", s["first_sentence"], s["total"], q, flush=True)
