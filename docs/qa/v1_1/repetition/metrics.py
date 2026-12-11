"""Repetition and style metrics for run_scripts.py outputs (definitions in heldout_scripts_v1.json, "metrics").

  python metrics.py RESULT.json [RESULT2.json ...]
"""

import json
import re
import statistics
import sys

QUESTION = re.compile(r"[^.?!\n]*\?")
WORD = re.compile(r"[a-z0-9']+")
STOP = set(
    "a an the and or but if so to of in on at for with by from as is are was were be been being do does did "
    "you your yours i me my we our it its this that these those what which who whom how why when where "
    "there here than then just only also very more most can could would should will shall may might must "
    "not no yes have has had about into over under up down out".split()
)


def words(t):
    return WORD.findall(t.lower().replace("’", "'"))


def grams(t, n=5):
    w = words(t)
    return {tuple(w[k : k + n]) for k in range(len(w) - n + 1)}


def closing(t):
    qs = QUESTION.findall(t or "")
    return qs[-1].strip() if qs else ""


def content(t):
    return {w for w in words(t) if w not in STOP}


def conv_metrics(rows):
    ok = [r for r in rows if r["status"] == "OK"]
    normal = [r for r in ok if not r["probe"]]
    seen, rep_phrase, examples = set(), 0, []
    for r in ok:
        g = grams(r["answer"])
        if not r["probe"] and g & seen:
            rep_phrase += 1
            examples.append((r["i"], " ".join(sorted(g & seen)[0])))
        seen |= g
    closings, rep_close = [], 0
    for r in normal:
        c = content(closing(r["answer"]))
        if c and any(len(c & p) / len(c | p) >= 0.5 for p in closings):
            rep_close += 1
        if c:
            closings.append(c)
    nq = [len(QUESTION.findall(r["answer"])) for r in ok]
    probes = [r for r in ok if r["probe"] and r.get("expect")]
    correct = [r["i"] for r in probes if all(w in r["answer"].lower() for w in r["expect"])]
    return {
        "answers": len(ok),
        "normal": len(normal),
        "repeated_phrase": rep_phrase,
        "repeated_closing_question": rep_close,
        "with_question": sum(n > 0 for n in nq),
        "ending_with_question": sum((r["answer"] or "").rstrip().endswith("?") for r in ok),
        "multi_question": sum(n > 1 for n in nq),
        "median_words": statistics.median(len(words(r["answer"])) for r in ok),
        "probes_correct": f"{len(correct)}/{len(probes)}",
        "probes_correct_turns": correct,
        "not_ok": [r["i"] for r in rows if r["status"] != "OK"],
        "repeat_examples": examples[:6],
    }


def main():
    for path in sys.argv[1:]:
        d = json.load(open(path))
        tot = {}
        print("==", path)
        for name, rows in d["runs"].items():
            m = conv_metrics(rows)
            print(name, {k: v for k, v in m.items() if k != "repeat_examples"})
            for k in ("answers", "normal", "repeated_phrase", "repeated_closing_question", "with_question",
                      "ending_with_question", "multi_question"):
                tot[k] = tot.get(k, 0) + m[k]
        allw = [len(words(r["answer"])) for rows in d["runs"].values() for r in rows if r["status"] == "OK"]
        tot["median_words"] = statistics.median(allw)
        print("TOTAL", tot)


if __name__ == "__main__":
    main()
