"""Long-conversation study (2026-12-06): join the server's turn log with the page's measurements.

Usage: python analyse.py SERVER_LOG page_metrics.json server_footprint.log > summary.json
The server log is the demo's own session log (one JSON record per event). The runs are separated
by its "reset" events; the first block (before the first reset) is the 3-turn smoke test.
"""

import json
import statistics
import sys

RUNS = ["smoke", "A_cooperative", "B_casual", "C_debater"]


def blocks(log_path):
    out, cur = [], []
    for line in open(log_path, encoding="utf-8"):
        d = json.loads(line)
        if d.get("event") == "reset":
            out.append(cur)
            cur = []
        elif d.get("event") == "turn":
            cur.append(d)
    out.append(cur)
    return out


def med(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 2) if xs else None


def main():
    log_path, page_path, foot_path = sys.argv[1:4]
    server = dict(zip(RUNS, blocks(log_path), strict=False))
    page = json.load(open(page_path, encoding="utf-8"))
    summary = {"runs": {}}
    for name in RUNS[1:]:
        s_turns, p_turns = server.get(name, []), page.get(name, [])
        rows = []
        for k, p in enumerate(p_turns):
            s = s_turns[k] if k < len(s_turns) else {}
            rows.append(
                {
                    "turn": p["i"],
                    "probe": p["probe"],
                    "input_tokens": s.get("input_tokens"),
                    "dropped_pairs": s.get("dropped_oldest_pairs"),
                    "first_text_s": s.get("first_text_seconds"),
                    "generated_tokens": s.get("generated_tokens"),
                    "hit_token_limit": s.get("generation_reached_limit"),
                    "status": s.get("status"),
                    "route": s.get("route"),
                    "note": bool(s.get("note")),
                    "first_audio_s": p["first_audio_s"],
                    "turn_s": p["turn_s"],
                    "audio_s": p["audio_s"],
                    "sentences": p["sentences"],
                    "max_gap_ms": max(p["gaps_ms"], default=0),
                    "overlaps": p["overlaps"],
                    "face_fps": p["face_fps"],
                    "page_fps": p["page_fps"],
                    "long_tasks": p["long_tasks"],
                    "heap_mb": p["heap_mb"],
                    "user": s.get("user"),
                    "answer": s.get("answer"),
                }
            )
        tens = {}
        for r in rows:
            b = f"{(r['turn'] - 1) // 10 * 10 + 1}-{(r['turn'] - 1) // 10 * 10 + 10}"
            tens.setdefault(b, []).append(r)
        summary["runs"][name] = {
            "turns": len(rows),
            "minutes": round(sum(r["turn_s"] for r in rows) / 60, 1),
            "first_dropped_turn": next((r["turn"] for r in rows if (r["dropped_pairs"] or 0) > 0), None),
            "by_ten_turns": {
                b: {
                    "input_tokens_max": max((r["input_tokens"] or 0) for r in rs),
                    "first_text_s_median": med([r["first_text_s"] for r in rs]),
                    "first_audio_s_median": med([r["first_audio_s"] for r in rs]),
                    "first_audio_s_max": max((r["first_audio_s"] or 0) for r in rs),
                    "audio_s_median": med([r["audio_s"] for r in rs]),
                    "face_fps_median": med([r["face_fps"] for r in rs]),
                    "heap_mb_max": max((r["heap_mb"] or 0) for r in rs),
                    "max_gap_ms": max(r["max_gap_ms"] for r in rs),
                    "overlaps": sum(r["overlaps"] for r in rs),
                    "long_tasks": sum(r["long_tasks"] for r in rs),
                    "hit_token_limit": sum(bool(r["hit_token_limit"]) for r in rs),
                    "not_ok": sum(r["status"] != "OK" for r in rs),
                    "source_notes": sum(r["note"] for r in rs),
                    "answers_ending_in_question": sum(str(r["answer"] or "").rstrip().endswith("?") for r in rs),
                }
                for b, rs in tens.items()
            },
            "rows": rows,
        }
    summary["server_footprint"] = [line.split(maxsplit=1) for line in open(foot_path, encoding="utf-8") if line.strip()]
    json.dump(summary, sys.stdout, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
