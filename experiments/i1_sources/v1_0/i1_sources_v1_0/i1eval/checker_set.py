"""The checker's labelled set: natural pairs, the blind sheet, the student subset and the ChatGPT batches.

PROTOCOL_v1_1.md section 7. A pair is one cited sentence of a draft that passed the mechanical
checks, with the premise the support check would give the checker (support.premise). Drafts come
from development questions only (the demo's check_comparison.py questions and the ad hoc questions
below), answered by Sources mode v1 (S1, corrected checks) and Sources mode v2. Every draft that
passes the mechanical checks counts, including v2 drafts that the support check then rejects, so
the set covers what the checker sees at run time.

`collect` writes `drafts.jsonl` (each inspected draft with its passages) and `pairs_natural.jsonl`
(one row per distinct premise and claim, with its provenance and, for v2, the run-time checker
score). `build_sheet` mixes a sample of the natural pairs with the constructed hard negatives, in a
seeded random order: the blind items (ID, premise, claim) and, separately, their key.
`choose_subset` draws the student's 40 items. `write_sheet` writes the items, the key, the subset
and the student's sheet. `chatgpt_batches` makes the fixed messages for ChatGPT (sections 1-3 of
the rules and the items, nothing else), and `parse_chatgpt` reads its replies back, strictly: a
reply that misses an item or gives an unknown label is an error, and that batch is sent again.
"""

from __future__ import annotations

import json
import random
import re
import time
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import gold as goldmod

RESULTS_ROOT = goldmod.REPO_ROOT / "results" / "i1_sources_v1_0" / "checker"
LABELLING_DIR = goldmod.PACKAGE_DIR / "labelling"
SHEET_SEED = 20261205
NATURAL_TARGET = 100  # PROTOCOL_v1_1.md section 7 (the research report advises 100-200 natural pairs)
LABELS = ("SUPPORTED", "NOT_SUPPORTED", "CONTRADICTED", "NOT_A_CLAIM")
CONSTRUCTED_TYPES = ("speaker_swap", "negation", "reversed_comparison", "overstated_conclusion")
RULES_FILE = LABELLING_DIR / "LABELLING_RULES_v1_0.md"
CHATGPT_DIR = LABELLING_DIR / "chatgpt"
# PROTOCOL_v1_1.md section 7, "Labellers and agreement"
SUBSET_SEED = 20261206
SUBSET_NATURAL = 32
SUBSET_PER_TYPE = 2
BATCH_SIZE = 25

# New development questions (not from the gold set or the I-3 scripts): (question, index followed).
# Indices count from the start of the full list (check_comparison.QUESTIONS first).
AD_HOC: tuple[tuple[str, int | None], ...] = (
    ("What does Socrates say about fearing death?", None),  # 20
    ("Does he think anyone knows what it is?", 20),
    ("Who is Anytus in the Meno?", None),  # 22
    ("What does he warn Socrates about?", 22),
    ("In the Gorgias, is rhetoric an art according to Socrates?", None),  # 24
    ("What does he compare it to instead?", 24),
    ("Why does Crito think Socrates should not worry about the cost of escaping?", None),  # 26
    ("And who else has offered to help?", 26),
    ("What charm for the headache does Socrates mention in the Charmides?", None),  # 28
    ("Where did he say he learned it?", 28),
    ("What do Laches and Nicias think of fighting in armour?", None),  # 30
    ("Do they agree with each other about it?", 30),
    ("Why does Polus admire the tyrant Archelaus?", None),  # 32
    ("Does Socrates think he is happy?", 32),
    ("How do Lysis and Menexenus come to talk with Socrates?", None),
    ("What does Socrates say about the poem of Simonides in the Protagoras?", None),
    ("In the Apology, what is the analogy with horse trainers?", None),  # 36
    ("Who did he say improves the youth then?", 36),
)


def questions() -> list[tuple[str, int | None]]:
    from avatar_demo.check_comparison import QUESTIONS

    return [*QUESTIONS, *AD_HOC]


def slim(hit: dict) -> dict:
    keys = ("passage_id", "source_id", "work", "speaker", "start_char", "end_char", "excerpt", "evidence_role")
    return {k: hit.get(k) for k in keys}


def recording_checks(base: type, sink: list[dict], state: dict) -> Any:
    """A DemoChecks subclass that records every inspected draft with its passages."""

    class RecordingChecks(base):
        def inspect_answer(self, raw: str, hits: list[dict], mode: str, *args: Any, **kw: Any) -> dict:
            v: dict = super().inspect_answer(raw, hits, mode, *args, **kw)
            sink.append(
                {
                    **state,
                    "mode": mode,
                    "raw": raw,
                    "normalized_answer": v["normalized_answer"],
                    "status": v["status"],
                    "risks": v["risks"],
                    "candidate_refs": v["candidate_refs"],
                    "hits": [slim(h) for h in hits],
                }
            )
            return v

    return RecordingChecks


def pairs_from_drafts(drafts: Sequence[dict], by_id: dict) -> list[dict]:
    """One row per distinct (premise, claim) of the mechanically accepted drafts, first occurrence first."""
    from avatar_demo.sources_v2 import support

    out: dict[tuple[str, str], dict] = {}
    for n, d in enumerate(drafts):
        if d["status"] not in ("GROUNDED_CANDIDATE", "PARTIAL_GROUNDED") or not d["candidate_refs"]:
            continue
        hits = d["hits"]
        for s in support.claims(support.split_sentences(d["normalized_answer"]), len(hits)):
            cited = [hits[r - 1] for r in s.refs]
            premise = support.premise(cited, by_id)
            key = (premise, s.claim)
            seen = {"draft": n, "system": d["system"], "question": d["question"], "turn": d["turn"]}
            if key in out:
                out[key]["seen"].append(seen)
                continue
            out[key] = {
                "premise": premise,
                "claim": s.claim,
                "sentence": s.text,
                "cited": [h["passage_id"] for h in cited],
                "seen": [seen],
            }
    rows = list(out.values())
    for i, r in enumerate(rows, 1):
        r["pair_id"] = f"N{i:03d}"
    return rows


def collect(out_root: Path = RESULTS_ROOT, log: Callable[[str], None] = print) -> Path:
    """Answer the development questions with Sources v1 and v2; write the drafts and the natural pairs."""
    from avatar_demo.config import DemoConfig
    from avatar_demo.demo_checks import DemoChecks, corrected_handle
    from avatar_demo.grounded import GroundedEngine
    from avatar_demo.runtime import load_backend
    from avatar_demo.sources_v2.engine import SourcesV2Engine

    from .retrieval_eval import git_state

    cfg = DemoConfig()
    backend = load_backend(cfg)
    drafts: list[dict] = []
    state: dict[str, Any] = {}
    checks_cls = recording_checks(DemoChecks, drafts, state)
    v1 = GroundedEngine(backend, cfg, policy="corrected")
    v1._handle = corrected_handle(v1.v11, checks_cls(v1.core, v1.v11))
    v2 = SourcesV2Engine(backend, cfg, retrieval="hybrid_rewrite", checker="minicheck", device="cpu")
    v2.checks = checks_cls(v2.core, v2.v11)
    engines = {"sources_v1": v1, "sources_v2": v2}
    turns: list[dict] = []
    histories: dict[tuple[str, int], list[dict]] = {}
    for i, (question, follows) in enumerate(questions()):
        for system, engine in engines.items():
            history = histories.get((system, follows), []) if follows is not None else []
            state.clear()
            state.update(system=system, question=question, turn=i)
            t0 = time.monotonic()
            g = engine.turn(list(history), question, mode="source")
            histories[(system, i)] = g.history
            attempts = g.record.get("attempts", [])
            turns.append(
                {
                    "turn": i,
                    "system": system,
                    "question": question,
                    "follows": follows,
                    "status": g.status,
                    "elapsed_seconds": round(time.monotonic() - t0, 1),
                    "support_checks": [a["validation"].get("support_check") for a in attempts],
                }
            )
            log(f"[{i:2d} {system}] {g.status} {turns[-1]['elapsed_seconds']}s  {question}")
    pairs = pairs_from_drafts(drafts, v1.ctx.by_id)
    scores = _runtime_scores(turns)
    for p in pairs:
        p["v2_runtime_support"] = scores.get(p["claim"])
    out = Path(out_root) / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True, exist_ok=False)
    _jsonl(out / "drafts.jsonl", drafts)
    _jsonl(out / "turns.jsonl", turns)
    _jsonl(out / "pairs_natural.jsonl", pairs)
    identity = {"git": git_state(), "engines": {k: e.info for k, e in engines.items()}, "questions": questions()}
    text = json.dumps(identity, indent=1, ensure_ascii=False, default=str).replace(str(Path.home()), "~")
    (out / "collect_identity.json").write_text(text + "\n", encoding="utf-8")
    log(f"{len(drafts)} drafts inspected, {len(pairs)} distinct pairs -> {out}")
    return out


def _runtime_scores(turns: Sequence[dict]) -> dict[str, float]:
    """Claim -> the run-time checker's score in a v2 turn (for the key only; never shown when labelling)."""
    scores: dict[str, float] = {}
    for t in turns:
        for sc in t["support_checks"]:
            for s in (sc or {}).get("sentences", []):
                scores.setdefault(s["claim"], s["support"])
    return scores


def _jsonl(path: Path, rows: Sequence[dict]) -> None:
    with path.open("x", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


# ------------------------------------------------------------------ the sheet
def build_sheet(
    natural: Sequence[dict], constructed: Sequence[dict], target: int = NATURAL_TARGET
) -> tuple[list, dict]:
    """Blind items (ID, premise, claim) in a seeded random order, and the key (origin of each item).

    The natural sample does not depend on the constructed items, so `sheet_natural` gives it before
    they are written; they must be made from pairs outside it.
    """
    rng = random.Random(SHEET_SEED)
    by_system: dict[str, list[dict]] = {}
    for p in natural:
        by_system.setdefault(p["seen"][0]["system"], []).append(p)
    chosen: list[dict] = []
    if len(natural) <= target:
        chosen = list(natural)
    else:  # an equal share per system where possible, then fill
        share = target // max(len(by_system), 1)
        rest: list[dict] = []
        for rows in by_system.values():
            rows = list(rows)
            rng.shuffle(rows)
            chosen += rows[:share]
            rest += rows[share:]
        rng.shuffle(rest)
        chosen += rest[: target - len(chosen)]
    needed = {c["from_pair"] for c in constructed}
    missing = needed - {p["pair_id"] for p in natural}
    if missing:
        raise ValueError(f"Constructed items refer to unknown pairs: {sorted(missing)}")
    for c in constructed:
        if c["type"] not in CONSTRUCTED_TYPES:
            raise ValueError(f"Unknown constructed type {c['type']!r}")
    twins = sorted(needed & {p["pair_id"] for p in chosen})
    if twins:  # PROTOCOL_v1_1.md section 7: no premise with both a sentence and its changed form
        raise ValueError(f"Constructed items made from natural items of the sheet: {twins}")
    pool = [("natural", p["pair_id"], p["premise"], p["claim"]) for p in chosen]
    by_pair = {p["pair_id"]: p for p in natural}
    pool += [("constructed", c["item_id"], by_pair[c["from_pair"]]["premise"], c["claim"]) for c in constructed]
    rng.shuffle(pool)
    items, key = [], {}
    for i, (origin, source_id, premise, claim) in enumerate(pool, 1):
        item_id = f"L{i:03d}"
        items.append({"item": item_id, "premise": premise, "claim": claim})
        key[item_id] = {"origin": origin, "source_id": source_id}
    return items, key


def sheet_natural(natural: Sequence[dict], target: int = NATURAL_TARGET) -> list[str]:
    """The pair IDs of the sheet's natural items (the same with or without constructed items)."""
    _, key = build_sheet(natural, [], target)
    return sorted(k["source_id"] for k in key.values())


SHEET_TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>__TITLE__</title>
<style>
body{font:16px/1.5 -apple-system,system-ui,sans-serif;max-width:900px;margin:2em auto;padding:0 1em;color:#222}
.premise{white-space:pre-wrap;background:#f6f6f3;border:1px solid #ddd;border-radius:6px;padding:.8em 1em;
font-family:Georgia,serif}
.claim{font-size:1.15em;background:#eef4ff;border-left:4px solid #3b6fd8;padding:.6em 1em;margin:1em 0}
button{font-size:1em;margin:.2em .3em .2em 0;padding:.45em .8em;border-radius:6px;border:1px solid #888;
background:#fff;cursor:pointer}
button.on{background:#3b6fd8;color:#fff;border-color:#3b6fd8}
#bar{display:flex;gap:1em;align-items:center;flex-wrap:wrap}
textarea{width:100%;height:3em}
.small{color:#666;font-size:.9em}
</style></head><body>
<h1>__TITLE__</h1>
<p class="small">Rules: LABELLING_RULES_v1_0.md. Keys: 1 SUPPORTED, 2 NOT SUPPORTED, 3 CONTRADICTED,
4 NOT A CLAIM; arrow keys move. Labels are kept in this browser until you save them.</p>
<p id="warn" style="color:#b00020;font-weight:bold"></p>
<div id="bar"><span id="pos"></span><span id="done"></span>
<button onclick="go(-1)">&larr; Previous</button><button onclick="go(1)">Next &rarr;</button>
<button onclick="nextOpen()">Next unlabelled</button><button onclick="save()">Save labels</button></div>
<h3>Premise</h3><div class="premise" id="premise"></div>
<h3>Claim</h3><div class="claim" id="claim"></div>
<div id="buttons"></div>
<p class="small">Note (optional)</p><textarea id="note" oninput="setNote(this.value)"></textarea>
<script>
const ITEMS = __ITEMS__;
const LABELS = ["SUPPORTED","NOT_SUPPORTED","CONTRADICTED","NOT_A_CLAIM"];
const STORE = "__STORE__";
let disk = null;
try { disk = window.localStorage; disk.getItem(STORE); } catch (e) { disk = null; }
let state = disk ? JSON.parse(disk.getItem(STORE) || "{}") : {};
if (!disk) document.getElementById("warn").textContent =
  "This browser does not keep labels for this page: they are lost if you close it. Save labels often.";
let i = 0;
function persist(){ if (disk) disk.setItem(STORE, JSON.stringify(state)); }
function show(){
  const it = ITEMS[i], s = state[it.item] || {};
  document.getElementById("premise").textContent = it.premise;
  document.getElementById("claim").textContent = it.claim;
  document.getElementById("note").value = s.note || "";
  document.getElementById("pos").textContent = "Item " + (i+1) + " of " + ITEMS.length + " (" + it.item + ")";
  document.getElementById("done").textContent = Object.values(state).filter(x=>x.label).length + " labelled";
  const b = document.getElementById("buttons"); b.innerHTML = "";
  LABELS.forEach((l,k)=>{ const e=document.createElement("button"); e.textContent=(k+1)+" "+l.replace(/_/g," ");
    if (s.label===l) e.className="on"; e.onclick=()=>label(l); b.appendChild(e); });
}
function label(l){ const id=ITEMS[i].item;
  state[id]=Object.assign(state[id]||{}, {label:l, at:new Date().toISOString()});
  persist(); if (i < ITEMS.length-1) i++; show(); }
function setNote(v){ const id=ITEMS[i].item; state[id]=Object.assign(state[id]||{}, {note:v}); persist(); }
function go(d){ i=Math.max(0,Math.min(ITEMS.length-1,i+d)); show(); }
function nextOpen(){ const k=ITEMS.findIndex((it,j)=>j>i && !(state[it.item]||{}).label);
  const f=ITEMS.findIndex(it=>!(state[it.item]||{}).label); i = k>=0 ? k : (f>=0 ? f : i); show(); }
function save(){ const out={version:"I1_SUPPORT_LABELS_V1_0", saved:new Date().toISOString(), labels:state};
  const a=document.createElement("a"); a.href=URL.createObjectURL(new Blob([JSON.stringify(out,null,1)],
  {type:"application/json"})); a.download="__DOWNLOAD__"; a.click(); }
document.addEventListener("keydown", e=>{ if (e.target.tagName==="TEXTAREA") return;
  if (e.key>="1" && e.key<="4") label(LABELS[+e.key-1]);
  if (e.key==="ArrowRight") go(1); if (e.key==="ArrowLeft") go(-1); });
show();
</script></body></html>
"""


def choose_subset(items: Sequence[dict], key: dict, types: dict[str, str]) -> list[str]:
    """The student's items: SUBSET_NATURAL natural and SUBSET_PER_TYPE of each constructed type, seeded."""
    rng = random.Random(SUBSET_SEED)
    natural = [it["item"] for it in items if key[it["item"]]["origin"] == "natural"]
    chosen = set(rng.sample(natural, min(SUBSET_NATURAL, len(natural))))
    built = [it["item"] for it in items if key[it["item"]]["origin"] == "constructed"]
    for t in CONSTRUCTED_TYPES:
        of_type = [i for i in built if types[key[i]["source_id"]] == t]
        chosen |= set(rng.sample(of_type, min(SUBSET_PER_TYPE, len(of_type))))
    return [it["item"] for it in items if it["item"] in chosen]


def sheet_html(items: Sequence[dict], title: str, store: str, download: str) -> str:
    data = json.dumps(list(items), ensure_ascii=False).replace("</", "<\\/")
    page = SHEET_TEMPLATE.replace("__TITLE__", title).replace("__STORE__", store).replace("__DOWNLOAD__", download)
    return page.replace("__ITEMS__", data)


def write_sheet(
    items: Sequence[dict], key: dict, subset: Sequence[str], out_dir: Path = LABELLING_DIR
) -> dict[str, Path]:
    """The items, the key, the subset and the student's sheet (the subset items only)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "student_sheet": out_dir / "support_sheet_student_v1_0.html",
        "items": out_dir / "support_items_v1_0.jsonl",
        "key": out_dir / "pairs_key_v1_0.json",
        "subset": out_dir / "student_subset_v1_0.json",
    }
    wanted = set(subset)
    page = sheet_html([it for it in items if it["item"] in wanted], "Support labelling v1.0 (student subset)",
                      "i1_support_labels_student_v1_0", "checker_labels_student_v1_0.json")  # fmt: skip
    paths["student_sheet"].write_text(page, encoding="utf-8")
    with paths["items"].open("w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    paths["key"].write_text(json.dumps(key, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    body = {"seed": SUBSET_SEED, "natural": SUBSET_NATURAL, "per_constructed_type": SUBSET_PER_TYPE,
            "items": list(subset)}  # fmt: skip
    paths["subset"].write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8")
    return paths


# ------------------------------------------------------------------ ChatGPT
CHATGPT_MESSAGE = """You are labelling items for a research evaluation. Each item has a PREMISE (passages from \
Benjamin Jowett's English translation of a Plato dialogue, with speaker labels) and a CLAIM (one sentence of an \
answer that cites those passages). Decide whether the premise supports the claim. Follow the labelling rules \
below exactly.

<rules>
__RULES__
</rules>

Instructions:
- Judge each item on its own, using only its premise (rule 1). Do not use the web, other tools, or what you know \
about Plato.
- Give each item one label: SUPPORTED, NOT_SUPPORTED, CONTRADICTED or NOT_A_CLAIM. Write the label exactly so.
- Before the label, give a reason of at most 25 words. For a label other than SUPPORTED, name the part of the \
claim that is not supported.
- Reply with one ```jsonl code block and nothing else. Write one JSON object per line, one line per item, in the \
order given, for example:
{"item": "__FIRST__", "reason": "...", "label": "SUPPORTED"}

This is batch __BATCH__ of __BATCHES__. It has __COUNT__ items, __FIRST__ to __LAST__.

<items>
__ITEMS__
</items>
"""


def rules_for_chatgpt(rules_text: str) -> str:
    """Sections 1-3 of the labelling rules, unchanged (the procedure, section 4 on, is for the student)."""
    start, end = rules_text.index("## 1. The item"), rules_text.index("## 4. Procedure")
    return rules_text[start:end].strip()


def chatgpt_batches(items: Sequence[dict], rules_text: str, size: int = BATCH_SIZE) -> list[dict]:
    """Consecutive batches of the items in sheet order, each with its complete message."""
    rules = rules_for_chatgpt(rules_text)
    chunks = [list(items[i : i + size]) for i in range(0, len(items), size)]
    out = []
    for n, chunk in enumerate(chunks, 1):
        body = "\n".join(
            f'<item id="{it["item"]}">\n<premise>\n{it["premise"]}\n</premise>\n<claim>{it["claim"]}</claim>\n</item>'
            for it in chunk
        )
        message = (
            CHATGPT_MESSAGE.replace("__RULES__", rules)
            .replace("__BATCH__", str(n))
            .replace("__BATCHES__", str(len(chunks)))
            .replace("__COUNT__", str(len(chunk)))
            .replace("__FIRST__", chunk[0]["item"])
            .replace("__LAST__", chunk[-1]["item"])
            .replace("__ITEMS__", body)
        )
        out.append({"name": f"batch_{n:02d}_of_{len(chunks):02d}", "items": [it["item"] for it in chunk],
                    "message": message})  # fmt: skip
    return out


def write_chatgpt(batches: Sequence[dict], out_dir: Path = CHATGPT_DIR) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for b in batches:
        path = out_dir / f"{b['name']}.md"
        path.write_text(b["message"], encoding="utf-8")
        paths.append(path)
    (out_dir / "batches_v1_0.json").write_text(
        json.dumps({b["name"]: b["items"] for b in batches}, indent=1) + "\n", encoding="utf-8"
    )
    return paths


_JSON_LINE = re.compile(r"^\s*(\{.*\})\s*,?\s*$")


def parse_reply(text: str, expected: Sequence[str]) -> tuple[dict[str, dict], list[str]]:
    """Labels from one reply, and its problems (empty if the reply is complete and valid)."""
    labels: dict[str, dict] = {}
    problems = []
    for line in text.splitlines():
        m = _JSON_LINE.match(line)
        if not m:
            continue
        try:
            obj = json.loads(m.group(1))
        except json.JSONDecodeError:
            problems.append(f"not JSON: {line.strip()[:60]}")
            continue
        item, label = obj.get("item"), obj.get("label")
        if item not in expected:
            problems.append(f"item not in this batch: {item!r}")
        elif item in labels:
            problems.append(f"item given twice: {item}")
        elif label not in LABELS:
            problems.append(f"unknown label for {item}: {label!r}")
        else:
            labels[item] = {"label": label, "note": str(obj.get("reason", ""))}
    missing = [i for i in expected if i not in labels]
    if missing:
        problems.append(f"{len(missing)} items without a valid label, first {missing[:5]}")
    return labels, problems
