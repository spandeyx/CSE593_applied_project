"""Build the P1A v0.5.2 held-out evaluation set and the blind labelling sheets.

See PLAN_v1_0.md. Deterministic: the same inputs and seed give the same files.
Standard library only. Reads the frozen theme candidates and passage batches;
runs no model and reads no model output or human label.

    python3 build_heldout.py --repo <VideoAvatar root> --out <dir>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import math
import random
import re
import sys
from collections import Counter
from pathlib import Path

SEED = 20261208
CANDIDATES = "data/corpus_structure/themes/candidates/p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl"
CANDIDATES_SHA256 = "c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a"
BATCHES = "data/corpus_structure/themes/batches/theme_mapping_batches_v0.1.jsonl"
BATCHES_SHA256 = "1b59db1714c050cd121023e80cda6dca2a2d5d83978c84a79484f2dc67430021"
DEV_HUMAN = "p1a_v0_5_2_human_judgments_calibration_smoke_reviewer1.csv"
DEV_HUMAN_SHA256 = "918627082b5c2755bca23dd5701a16948d9bac6657af592a60204db7dc15dbc4"

PER_THEME = {"retrieved": 6, "same_work_random": 4, "other_work_random": 2}
RETRIEVED_EXCLUSION_DEPTH = 30   # same-work random items are drawn from below this BM25 rank
MIN_WORDS, MAX_WORDS = 15, 250
N_ANCHORS = 8
ITEM_SOURCE = "p1a_heldout_v1_0"

LABELS = ["DIRECT_SUPPORT", "QUALIFIED_SUPPORT", "CONTEXT_REQUIRED", "CHALLENGES", "RELATED_ONLY", "NO_SUPPORT"]
REASONS = ["ANAPHORA_DEIXIS", "ELLIPTICAL_REPLY", "ARGUMENT_DEPENDENCY", "SPEAKER_QUOTATION_AMBIGUITY",
           "CHUNK_BOUNDARY_TRUNCATION", "LOCAL_DISCOURSE_DEPENDENCY"]
STOP = set("""a an and are as at be been but by can could did do does for from had has have how if in into is it its
of on or our over so such than that the their them then there these they this those to under up was we were what
when whether which while who whom why will with would you your not no nor only own same too very just also about
between whose each other others itself""".split())


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read_jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z]+", text.lower()) if t not in STOP and len(t) > 2]


def words(text: str) -> int:
    return len(text.split())


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.2, b: float = 0.75):
        self.docs, self.k1, self.b = docs, k1, b
        self.avg = sum(len(d) for d in docs) / max(1, len(docs))
        df = Counter()
        for d in docs:
            df.update(set(d))
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.tf = [Counter(d) for d in docs]

    def score(self, q: list[str], i: int) -> float:
        tf, dl = self.tf[i], len(self.docs[i])
        s = 0.0
        for t in q:
            if t in tf:
                f = tf[t]
                s += self.idf.get(t, 0.0) * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avg))
        return s


def theme_text(c: dict) -> str:
    return f"{c['candidate_theme_label'].replace('_', ' ')}. {c['candidate_definition']}"


def opaque_key(item_id: str) -> str:
    return "K" + hashlib.sha256(f"{SEED}:{item_id}".encode()).hexdigest()[:6].upper()


def build(repo: Path) -> dict:
    for rel, pin in ((CANDIDATES, CANDIDATES_SHA256), (BATCHES, BATCHES_SHA256), (DEV_HUMAN, DEV_HUMAN_SHA256)):
        got = sha256_file(repo / rel)
        if got != pin:
            raise SystemExit(f"{rel}: SHA-256 {got} != pinned {pin}")
    cands = read_jsonl(repo / CANDIDATES)
    batches = read_jsonl(repo / BATCHES)
    with (repo / DEV_HUMAN).open(encoding="utf-8", newline="") as f:
        dev_rows = list(csv.DictReader(f))
    dev_passages = {r["target_passage_id"] for r in dev_rows}

    # Passages per work, in canonical order (all batches of the work).
    by_work: dict[str, list[dict]] = {}
    for b in batches:
        for p in b["passages"]:
            by_work.setdefault(b["work"], []).append({"passage_id": p["passage_id"], "text": p["text"], "work": b["work"]})
    themed_works = sorted({c["work"] for c in cands})

    def eligible(p: dict) -> bool:
        return p["passage_id"] not in dev_passages and MIN_WORDS <= words(p["text"]) <= MAX_WORDS

    rng = random.Random(SEED)
    items: list[dict] = []
    for c in sorted(cands, key=lambda x: x["candidate_id"]):
        work = c["work"]
        pool = by_work[work]
        bm = BM25([tokens(p["text"]) for p in pool])
        q = tokens(theme_text(c))
        ranked = sorted(range(len(pool)), key=lambda i: (-bm.score(q, i), i))
        rank_of = {pool[i]["passage_id"]: r + 1 for r, i in enumerate(ranked)}
        chosen: list[tuple[dict, str]] = []
        for i in ranked:
            if len([x for x in chosen if x[1] == "retrieved"]) == PER_THEME["retrieved"]:
                break
            if eligible(pool[i]):
                chosen.append((pool[i], "retrieved"))
        top = {pool[i]["passage_id"] for i in ranked[:RETRIEVED_EXCLUSION_DEPTH]}
        same = [p for p in pool if eligible(p) and p["passage_id"] not in top]
        chosen += [(p, "same_work_random") for p in rng.sample(same, PER_THEME["same_work_random"])]
        other = [p for w in themed_works if w != work for p in by_work[w] if eligible(p)]
        chosen += [(p, "other_work_random") for p in rng.sample(other, PER_THEME["other_work_random"])]
        for p, stratum in chosen:
            item_id = f"{c['candidate_id']}__target__{p['passage_id']}"
            items.append({
                "item_id": item_id, "candidate_id": c["candidate_id"], "target_passage_id": p["passage_id"],
                "item_source": ITEM_SOURCE, "theme_work": work, "passage_work": p["work"],
                "stratum": stratum, "bm25_rank_in_theme_work": rank_of.get(p["passage_id"]),
                "words": words(p["text"]), "key": opaque_key(item_id),
                "_theme_label": c["candidate_theme_label"], "_definition": c["candidate_definition"], "_text": p["text"],
            })
    ids = [x["item_id"] for x in items]
    keys = [x["key"] for x in items]
    if len(set(ids)) != len(ids) or len(set(keys)) != len(keys):
        raise SystemExit("duplicate item or key")

    # Anchor (practice) items from the development set, for reviewer calibration (protocol §10.4).
    dev_sorted = sorted(dev_rows, key=lambda r: r["item_id"])
    anchors = random.Random(SEED + 1).sample(dev_sorted, N_ANCHORS)
    cand_by_id = {c["candidate_id"]: c for c in cands}
    text_by_pid = {p["passage_id"]: p["text"] for w in by_work.values() for p in w}
    anchor_items = [{"key": f"A{n+1:02d}", "item_id": r["item_id"], "work": r["work"],
                     "_theme_label": cand_by_id[r["candidate_id"]]["candidate_theme_label"],
                     "_definition": cand_by_id[r["candidate_id"]]["candidate_definition"],
                     "_text": text_by_pid[r["target_passage_id"]]} for n, r in enumerate(anchors)]
    return {"items": items, "anchors": anchor_items, "dev_passages_excluded": len(dev_passages)}


# ------------------------------------------------------------------ sheets

def sheet_html(title: str, sheet_id: str, guide_html: str, rows: list[dict]) -> str:
    cards = []
    for n, r in enumerate(rows, 1):
        opts = "".join(f'<label><input type="radio" name="l_{r["key"]}" value="{l}"> {l}</label>' for l in LABELS)
        reasons = "".join(f'<option value="{x}">{x}</option>' for x in REASONS)
        cards.append(f"""
<section class="card" data-key="{r['key']}">
  <div class="hd"><b>{n} / {len(rows)}</b> &nbsp; item <code>{r['key']}</code> &nbsp; work: <b>{html.escape(r['work'])}</b></div>
  <div class="theme"><b>Theme:</b> {html.escape(r['_theme_label'].replace('_', ' '))}<br><b>Frozen definition:</b> {html.escape(r['_definition'])}</div>
  <pre class="passage">{html.escape(r['_text'])}</pre>
  <div class="labels">{opts}</div>
  <div class="ctx">Context reason (only for CONTEXT_REQUIRED): <select name="r_{r['key']}"><option value="">—</option>{reasons}</select></div>
  <div class="note">Note (optional): <input type="text" name="n_{r['key']}" size="80"></div>
</section>""")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>
body{{font:15px/1.5 -apple-system,Segoe UI,Helvetica,Arial,sans-serif;max-width:900px;margin:24px auto;padding:0 16px;color:#1f1f1f}}
.card{{border:1px solid #ddd;border-radius:8px;padding:14px 16px;margin:16px 0}} .card.done{{border-color:#257de0;background:#f5f9fe}}
.hd{{color:#555;font-size:13px}} .theme{{margin:8px 0;background:#fafafa;padding:8px 10px;border-radius:6px}}
pre.passage{{white-space:pre-wrap;font:15px/1.55 Georgia,serif;background:#fff;border-left:3px solid #9c9c9c;padding:6px 12px}}
.labels label{{display:inline-block;margin:4px 14px 4px 0;font-size:14px}} .ctx,.note{{margin-top:6px;font-size:13px;color:#444}}
#bar{{position:sticky;top:0;background:#fff;border-bottom:1px solid #ddd;padding:10px 0;z-index:2}} button{{font-size:14px;padding:6px 12px}}
details{{background:#fafafa;border:1px solid #ddd;border-radius:8px;padding:8px 14px}}
</style></head><body>
<h1 style="font-size:22px">{html.escape(title)}</h1>
<details open><summary><b>Labelling guide (read before starting)</b></summary>{guide_html}</details>
<div id="bar"><span id="prog"></span> &nbsp; <button onclick="dl()">Download my labels (CSV)</button>
&nbsp; <span style="font-size:12px;color:#666">Answers are saved in this browser as you go.</span></div>
{''.join(cards)}
<script>
const SHEET="{sheet_id}";const K="labels_"+SHEET;let S=JSON.parse(localStorage.getItem(K)||"{{}}");
const cards=[...document.querySelectorAll('.card')];
function save(){{localStorage.setItem(K,JSON.stringify(S));prog();}}
function prog(){{let d=0;cards.forEach(c=>{{const k=c.dataset.key;const ok=S[k]&&S[k].l&&(S[k].l!=="CONTEXT_REQUIRED"||S[k].r);c.classList.toggle('done',!!ok);if(ok)d++;}});
document.getElementById('prog').textContent=d+" of "+cards.length+" labelled";}}
cards.forEach(c=>{{const k=c.dataset.key;S[k]=S[k]||{{}};
 c.querySelectorAll('input[type=radio]').forEach(i=>{{if(S[k].l===i.value)i.checked=true;i.onchange=()=>{{S[k].l=i.value;save();}};}});
 const r=c.querySelector('select');r.value=S[k].r||"";r.onchange=()=>{{S[k].r=r.value;save();}};
 const n=c.querySelector('input[type=text]');n.value=S[k].n||"";n.oninput=()=>{{S[k].n=n.value;save();}};}});
prog();
function q(s){{return '"'+String(s||"").replace(/"/g,'""')+'"';}}
function dl(){{let out="sheet,key,label,context_reason,note\\n";cards.forEach(c=>{{const k=c.dataset.key;const v=S[k]||{{}};
 out+=[SHEET,k,v.l||"",v.l==="CONTEXT_REQUIRED"?(v.r||""):"",v.n||""].map(q).join(",")+"\\n";}});
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([out],{{type:"text/csv"}}));a.download=SHEET+"_labels.csv";a.click();}}
</script></body></html>
"""


FORM_CHOICES = ["DIRECT_SUPPORT", "QUALIFIED_SUPPORT", "CHALLENGES", "RELATED_ONLY", "NO_SUPPORT"] + \
               [f"CONTEXT_REQUIRED — {r}" for r in REASONS]
ITEMS_PER_PAGE = 12


def forms_script(guide: str, forms: dict[str, list[dict]]) -> str:
    """Google Apps Script that creates one Google Form per sheet in the user's own account."""
    items: dict[str, dict] = {}
    order: dict[str, list[str]] = {}
    for name, rows in forms.items():
        order[name] = [r["key"] for r in rows]
        for r in rows:
            items[r["key"]] = {"w": r["work"], "t": r["_theme_label"].replace("_", " "), "d": r["_definition"], "p": r["_text"]}
    titles = {"A": "P1A held-out labelling — annotator A", "B": "P1A held-out labelling — annotator B",
              "anchor": "P1A practice items (8, not part of the test)"}
    fns = "\n".join(f"function create_{n}() {{ makeForm_('{n}', {json.dumps(titles[n])}); }}" for n in order)
    return f"""// Generated by build_heldout.py (P1A held-out v1.0). Creates Google Forms in YOUR account.
// 1. Open https://script.google.com, New project, paste this whole file, Save.
// 2. Choose create_anchor in the toolbar menu and press Run; allow the permissions it asks for.
// 3. Do the same for create_A and create_B (one at a time; each takes 1-3 minutes).
// 4. Open View > Logs (or Execution log): it prints each form's share link and edit link.
const GUIDE = {json.dumps(guide)};
const CHOICES = {json.dumps(FORM_CHOICES)};
const PER_PAGE = {ITEMS_PER_PAGE};
const ITEMS = {json.dumps(items, ensure_ascii=False)};
const ORDER = {json.dumps(order)};
{fns}
function makeForm_(name, title) {{
  const rows = ORDER[name].map(function (k) {{ var r = ITEMS[k]; return {{k: k, w: r.w, t: r.t, d: r.d, p: r.p}}; }});
  const form = FormApp.create(title);
  form.setDescription(GUIDE);
  form.setProgressBar(true);
  form.setCollectEmail(false);
  form.setAllowResponseEdits(true);
  form.setShowLinkToRespondAgain(false);
  form.setShuffleQuestions(false);
  try {{ form.setRequireLogin(false); }} catch (e) {{ Logger.log('setRequireLogin not available: ' + e); }}
  form.addTextItem().setTitle('Your initials (so the two annotators can be told apart)').setRequired(true);
  rows.forEach(function (r, i) {{
    if (i > 0 && i % PER_PAGE === 0) form.addPageBreakItem().setTitle('Items ' + (i + 1) + '–' + Math.min(i + PER_PAGE, rows.length) + ' of ' + rows.length);
    form.addMultipleChoiceItem()
      .setTitle('[' + r.k + '] ' + (i + 1) + '/' + rows.length + ' · ' + r.w + ' · Theme: ' + r.t)
      .setHelpText('FROZEN DEFINITION: ' + r.d + '\\n\\nPASSAGE:\\n' + r.p)
      .setChoiceValues(CHOICES)
      .setRequired(true);
  }});
  form.setConfirmationMessage('Thank you. Your answers are recorded. Please do not discuss items with the other annotator until both of you have finished.');
  try {{ if (form.setPublished) form.setPublished(true); }} catch (e) {{ Logger.log('setPublished: ' + e); }}
  Logger.log(name + ' SHARE LINK (send to the annotator): ' + form.getPublishedUrl());
  Logger.log(name + ' EDIT LINK (keep for yourself): ' + form.getEditUrl());
}}
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    here = Path(__file__).resolve().parent
    res = build(a.repo)
    items = res["items"]
    out = a.out
    (out / "for_annotators").mkdir(parents=True, exist_ok=True)
    (out / "not_for_annotators").mkdir(parents=True, exist_ok=True)

    # 1. Runner manifest (explicit items; the frozen runner reads only these fields).
    with (out / "not_for_annotators" / "heldout_items_v1_0.jsonl").open("w", encoding="utf-8") as f:
        for x in items:
            f.write(json.dumps({k: x[k] for k in ("item_id", "candidate_id", "target_passage_id", "item_source")}) + "\n")
    # 2. Stratum key (hidden from annotators until adjudication is finished).
    with (out / "not_for_annotators" / "stratum_key_v1_0.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["key", "item_id", "candidate_id", "target_passage_id", "theme_work", "passage_work", "stratum", "bm25_rank_in_theme_work", "words"])
        for x in items:
            w.writerow([x[k] for k in ("key", "item_id", "candidate_id", "target_passage_id", "theme_work", "passage_work", "stratum", "bm25_rank_in_theme_work", "words")])
    # 3. Sheets: each annotator gets the same items in a different seeded order.
    guide = (here / "LABELLING_GUIDE_v1_0.md").read_text(encoding="utf-8")
    guide_html = "<div style='white-space:pre-wrap;font-size:14px'>" + html.escape(guide) + "</div>"
    def rows(xs):
        return [{"key": x["key"], "work": x["theme_work"], "_theme_label": x["_theme_label"],
                 "_definition": x["_definition"], "_text": x["_text"]} for x in xs]
    form_rows: dict[str, list[dict]] = {"anchor": res["anchors"]}
    for name, seed in (("A", SEED + 11), ("B", SEED + 22)):
        order = sorted(items, key=lambda x: x["key"])
        random.Random(seed).shuffle(order)
        form_rows[name] = rows(order)
        (out / "for_annotators" / f"heldout_sheet_annotator_{name}.html").write_text(
            sheet_html(f"P1A held-out labelling — annotator {name}", f"heldout_{name}", guide_html, rows(order)), encoding="utf-8")
    (out / "for_annotators" / "anchor_practice_sheet.html").write_text(
        sheet_html("P1A anchor practice (development items, not part of the test)", "anchor", guide_html, res["anchors"]), encoding="utf-8")
    (out / "for_google_forms").mkdir(parents=True, exist_ok=True)
    (out / "for_google_forms" / "create_forms.gs").write_text(forms_script(guide, form_rows), encoding="utf-8")
    # 4. Held-out manifest required by protocol §11.
    strata = Counter(x["stratum"] for x in items)
    manifest = {
        "file": "p1a_v0_5_2_heldout_manifest_v0_1.json",
        "experiment": "P1A v0.5.2 held-out evaluation v1.0 (experiments/p1a_heldout/v1_0, PLAN_v1_0.md)",
        "protocol_version": "P1A_evidence_v0.5.2_protocol_v0.1",
        "protocol_sha256": "653ebfd6f48fdf13637b7dd5ac7038aee599d7c83bc9c5ecae1e5b534e2dc300",
        "prompt_version": "P1A_semantic_support_prompts_v0.5.2_v0.1",
        "model": "Qwen/Qwen3-4B-Instruct-2507", "model_revision": "abcc171021d4f320b2e7f47c6f0deca67ded870c",
        "context_policy": "C0 target only; C1 +-1 passage; C2 +-2 passages; cap 1600 source tokens (runner v0.5.2, unchanged)",
        "decoding": {"do_sample": False, "max_new_tokens": 80},
        "item_count": len(items), "items_by_stratum": dict(strata),
        "source_works": sorted({x["theme_work"] for x in items} | {x["passage_work"] for x in items}),
        "sampling_method": (f"For each of the 12 frozen themes: the top {PER_THEME['retrieved']} eligible passages of the theme's work by BM25 "
                            f"(query: theme label + frozen definition); {PER_THEME['same_work_random']} random eligible passages of the same work "
                            f"below BM25 rank {RETRIEVED_EXCLUSION_DEPTH}; {PER_THEME['other_work_random']} random eligible passages from the other three themed works. "
                            f"Eligible: {MIN_WORDS}-{MAX_WORDS} words and not one of the {res['dev_passages_excluded']} development passages."),
        "random_seed": SEED,
        "inputs": {CANDIDATES: CANDIDATES_SHA256, BATCHES: BATCHES_SHA256, DEV_HUMAN: DEV_HUMAN_SHA256},
        "item_ids": [x["item_id"] for x in items],
        "builder_sha256": sha256_file(Path(__file__).resolve()),
    }
    (out / "not_for_annotators" / "p1a_v0_5_2_heldout_manifest_v0_1.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"{len(items)} items {dict(strata)}; anchors {len(res['anchors'])}; out {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
