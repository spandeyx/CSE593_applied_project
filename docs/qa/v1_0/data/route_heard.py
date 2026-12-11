import json, sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from client import new_session, turn
rows = json.load(open("stt.json"))
out = []
for r in rows:
    if r["voice"] == "kokoro": continue
    said_route = None
    res = turn(new_session("conversation"), r["heard"])
    d = res["done"] or {}
    out.append({**r, "route_heard": d.get("route"), "note": d.get("note")})
said = {}
for q in sorted({r["said"] for r in out}):
    res = turn(new_session("conversation"), q); said[q] = (res["done"] or {}).get("route")
for r in out:
    r["route_said"] = said[r["said"]]
    print(f"{r['voice']:9} said={r['route_said']:12} heard={str(r['route_heard']):12} {r['heard']!r}")
json.dump(out, open("stt_routes.json", "w"), indent=1)
