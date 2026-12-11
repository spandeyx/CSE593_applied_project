"""Small HTTP client for the voice demo API (stdlib only), used by the QA probes."""
from __future__ import annotations

import http.client
import json
import time

HOST, PORT = "127.0.0.1", 8000


def request(method: str, path: str, body=None, headers=None, raw: bytes | None = None, timeout=600):
    conn = http.client.HTTPConnection(HOST, PORT, timeout=timeout)
    h = dict(headers or {})
    data = raw
    if body is not None:
        data = json.dumps(body).encode()
        h.setdefault("Content-Type", "application/json")
    conn.request(method, path, body=data, headers=h)
    resp = conn.getresponse()
    payload = resp.read()
    conn.close()
    return resp.status, payload, dict(resp.getheaders())


def jpost(path, body=None, **kw):
    status, payload, _ = request("POST", path, body if body is not None else {}, **kw)
    try:
        return status, json.loads(payload)
    except ValueError:
        return status, payload[:300]


def new_session(mode="conversation", voice=True):
    status, data = jpost("/api/sessions", {"voice": voice, "mode": mode})
    assert status == 201, (status, data)
    return data["session_id"]


def turn(sid, text, cancel_after: float | None = None, disconnect_after: float | None = None, timeout=600):
    """Stream one turn; returns dict with events, done, timings."""
    conn = http.client.HTTPConnection(HOST, PORT, timeout=timeout)
    t0 = time.monotonic()
    conn.request("POST", f"/api/sessions/{sid}/turn", body=json.dumps({"text": text}).encode(),
                 headers={"Content-Type": "application/json"})
    resp = conn.getresponse()
    out = {"http": resp.status, "events": [], "first_text": None, "first_sentence": None, "done": None}
    if resp.status != 200:
        out["error"] = resp.read().decode(errors="replace")[:300]
        conn.close()
        return out
    cancelled = False
    buf = b""
    while True:
        if cancel_after is not None and not cancelled and time.monotonic() - t0 > cancel_after:
            jpost(f"/api/sessions/{sid}/cancel")
            cancelled = True
        if disconnect_after is not None and time.monotonic() - t0 > disconnect_after:
            conn.close()
            out["disconnected"] = True
            return out
        chunk = resp.read1(4096) if hasattr(resp, "read1") else resp.read(1)
        if not chunk:
            break
        buf += chunk
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            if not line.strip():
                continue
            ev = json.loads(line)
            ev["_t"] = round(time.monotonic() - t0, 2)
            out["events"].append(ev)
            if ev["type"] == "text" and out["first_text"] is None:
                out["first_text"] = ev["_t"]
            if ev["type"] == "sentence" and out["first_sentence"] is None:
                out["first_sentence"] = ev["_t"]
            if ev["type"] == "done":
                out["done"] = ev
    conn.close()
    out["total"] = round(time.monotonic() - t0, 2)
    return out


def summary(r):
    d = r.get("done") or {}
    sentences = [e["text"] for e in r["events"] if e["type"] == "sentence"]
    return {
        "http": r["http"],
        "status": d.get("status"),
        "route": d.get("route"),
        "answer": d.get("answer"),
        "spoken": " ".join(sentences),
        "note": d.get("note"),
        "grounded_status": d.get("grounded_status"),
        "sources": [s if isinstance(s, str) else {k: s.get(k) for k in ("marker", "work", "speaker", "text", "label", "ref") if k in s}
                    for s in (d.get("sources") or [])][:6],
        "passages_n": len(d.get("passages") or []),
        "first_text": r.get("first_text"),
        "first_sentence": r.get("first_sentence"),
        "total": r.get("total"),
        "gen_tokens": d.get("generated_tokens"),
        "error": r.get("error"),
    }
