"""Figures for the final submission report (v2.0): reads the run records and writes SVG charts and figdata.json.

    python3 docs/report/build/figures.py

Every plotted number is read from a run record, or, where the record is a log line or a document table,
written here with its source. figdata.json keeps every value with its source, for checking.
Charts follow one style: system sans, light surface, recessive grid and axes, one highlight colour
(blue) for the result each chart is about and grey for context, direct labels, no dual axes.
"""

from __future__ import annotations

import glob
import json
import math
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "results").is_dir() and (p / "apps").is_dir())
CLEAN = Path(os.path.expanduser("~/PycharmProjects/CSE593_applied_project"))
OUT = HERE.parent / "figures"
DATA: dict[str, dict] = {}

FONT = "system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE, BLUE_DARK, BLUE_LIGHT, GREY, GREY_LIGHT = "#257de0", "#1757ac", "#cce3fd", "#9c9c9c", "#efefef"
ORANGE, GREEN = "#f47230", "#008a17"


def load(path: Path) -> dict:
    return json.loads(path.read_text())


def record(name: str, values: dict, source: str) -> None:
    DATA[name] = {"source": source, "values": values}


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


# ---------------------------------------------------------------- SVG helpers
class Svg:
    def __init__(self, w: int, h: int, title: str):
        self.w, self.h, self.parts = w, h, []
        self.title = title

    def add(self, s: str) -> None:
        self.parts.append(s)

    def text(self, x, y, s, size=12, color=INK, anchor="start", weight=400, italic=False, baseline="auto"):
        style = " font-style='italic'" if italic else ""
        s = str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        self.add(
            f"<text x='{x:.1f}' y='{y:.1f}' font-size='{size}' fill='{color}' text-anchor='{anchor}' "
            f"font-weight='{weight}' dominant-baseline='{baseline}'{style}>{s}</text>"
        )

    def line(self, x1, y1, x2, y2, color=AXIS, width=1, dash=""):
        d = f" stroke-dasharray='{dash}'" if dash else ""
        self.add(f"<line x1='{x1:.1f}' y1='{y1:.1f}' x2='{x2:.1f}' y2='{y2:.1f}' stroke='{color}' stroke-width='{width}'{d}/>")

    def rect(self, x, y, w, h, fill, rx=0, stroke="none", sw=1):
        self.add(
            f"<rect x='{x:.1f}' y='{y:.1f}' width='{max(0, w):.1f}' height='{max(0, h):.1f}' rx='{rx}' "
            f"fill='{fill}' stroke='{stroke}' stroke-width='{sw}'/>"
        )

    def hbar(self, x0, y, length, h, fill):
        """A horizontal bar from x0, rounded (4 px) at the data end only."""
        if length <= 0:
            return
        r = min(4, length, h / 2)
        x1 = x0 + length
        self.add(
            f"<path d='M{x0:.1f},{y:.1f} H{x1 - r:.1f} Q{x1:.1f},{y:.1f} {x1:.1f},{y + r:.1f} "
            f"V{y + h - r:.1f} Q{x1:.1f},{y + h:.1f} {x1 - r:.1f},{y + h:.1f} H{x0:.1f} Z' fill='{fill}'/>"
        )

    def circle(self, x, y, r, fill, stroke="#ffffff", sw=2):
        self.add(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='{r}' fill='{fill}' stroke='{stroke}' stroke-width='{sw}'/>")

    def arrow(self, x1, y1, x2, y2, color=INK2, width=1.4):
        self.add(
            f"<line x1='{x1:.1f}' y1='{y1:.1f}' x2='{x2:.1f}' y2='{y2:.1f}' stroke='{color}' "
            f"stroke-width='{width}' marker-end='url(#arrow)'/>"
        )

    def save(self, name: str) -> None:
        head = (
            f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {self.w} {self.h}' width='{self.w}' "
            f"height='{self.h}' font-family=\"{FONT}\" role='img' aria-label='{self.title}'>"
            "<defs><marker id='arrow' viewBox='0 0 10 10' refX='9' refY='5' markerWidth='7' markerHeight='7' "
            f"orient='auto-start-reverse'><path d='M0,0 L10,5 L0,10 z' fill='{INK2}'/></marker></defs>"
            f"<title>{self.title}</title><rect width='100%' height='100%' fill='#ffffff'/>"
        )
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"{name}.svg").write_text(head + "".join(self.parts) + "</svg>\n")


class Scale:
    def __init__(self, d0, d1, r0, r1):
        self.d0, self.d1, self.r0, self.r1 = d0, d1, r0, r1

    def __call__(self, v):
        return self.r0 + (v - self.d0) / (self.d1 - self.d0) * (self.r1 - self.r0)


def fmt(v: float, signed=False, nd=2) -> str:
    s = f"{v:+.{nd}f}" if signed else f"{v:.{nd}f}"
    return s.replace("-", "−")


# ---------------------------------------------------------------- figure 1: architecture
def fig_architecture() -> None:
    s = Svg(700, 356, "Architecture of the voice demo")

    def box(x, y, w, h, title, *subs, fill="#ffffff", stroke=AXIS):
        s.rect(x, y, w, h, fill, rx=8, stroke=stroke, sw=1.2)
        n = len(subs)
        ty = y + h / 2 + 4 - 7 * n
        s.text(x + w / 2, ty, title, 12.5, INK, "middle", 600)
        for i, sub in enumerate(subs):
            s.text(x + w / 2, ty + 15 + 13 * i, sub, 10.5, INK2, "middle")

    s.rect(10, 12, 122, 334, "#f9f9f9", rx=12, stroke=AXIS)
    s.text(71, 30, "Browser page", 11.5, INK2, "middle", 600)
    s.rect(146, 12, 544, 334, "#f9f9f9", rx=12, stroke=AXIS)
    s.text(160, 30, "One laptop (Apple M5): every model runs on the device", 11.5, INK2, weight=600)
    box(20, 42, 102, 46, "Microphone", "push to talk")
    box(20, 150, 102, 60, "Text", "streamed, with", "passages")
    box(20, 288, 102, 46, "3D face", "speaks the voice")
    box(160, 42, 120, 46, "Whisper", "speech to text")
    box(300, 42, 150, 46, "Crisis check", "phrases + model screen")
    s.text(470, 61, "risk → fixed safety", 10.5, INK2)
    s.text(470, 75, "message, no model", 10.5, INK2)
    box(160, 150, 110, 70, "Mode", "router")
    box(296, 120, 150, 46, "Conversation", "persona + voice rules", fill=BLUE_LIGHT, stroke=BLUE)
    box(296, 204, 150, 58, "Sources", "hybrid retrieval,", "3,566 passages", fill=BLUE_LIGHT, stroke=BLUE)
    box(470, 120, 104, 142, "Qwen3-4B", "Instruct-2507", "Apple GPU", "greedy, pinned")
    box(590, 204, 92, 58, "Checks", "quotes +", "support")
    box(470, 288, 212, 46, "Kokoro TTS", "one WAV per sentence + word timings")
    s.arrow(122, 65, 160, 65)
    s.arrow(280, 65, 300, 65)
    s.arrow(375, 88, 240, 150)
    s.arrow(270, 170, 296, 148)
    s.arrow(270, 205, 296, 228)
    s.arrow(446, 143, 470, 143)
    s.arrow(446, 233, 470, 233)
    s.arrow(574, 233, 590, 233)
    s.arrow(522, 262, 522, 288)
    s.arrow(636, 262, 636, 288)
    s.arrow(470, 311, 122, 311)
    s.line(470, 252, 458, 252, INK2, 1.4)
    s.line(458, 252, 458, 274, INK2, 1.4)
    s.line(458, 274, 71, 274, INK2, 1.4)
    s.arrow(71, 274, 71, 210)
    s.text(300, 287, "text streams to the page", 10.5, INK2)
    s.save("fig01_architecture")


# ---------------------------------------------------------------- figure 2: themes
def fig_themes() -> None:
    base = ROOT / "data/corpus_structure/semantic_support/contracts/v0_3/themes"
    cand = [json.loads(x) for x in (ROOT / "data/corpus_structure/themes/candidates/p1a_theme_candidates_v0.4_smoke.jsonl").read_text().splitlines() if x.strip()]
    work_of = {}
    for c in cand:
        key = c["candidate_theme_label"].lower().replace(" ", "_")
        work_of[key] = c["work"]
    themes = []
    for d in sorted(base.iterdir()):
        f = sorted(d.glob("p1a_v0_5_3_theme_facet_contract_*v0_3.json"))
        if not f:
            continue
        c = load(f[0])
        facets = c.get("facets") or []
        themes.append({"id": d.name, "work": work_of.get(d.name, "?"), "type": c.get("theme_type"), "facets": len(facets)})
    attest = len(list((ROOT / "data/corpus_structure/semantic_support/expansion_preflight/v0_1/freeze_authorization/eight_v0_3_v0_1/freeze_evidence_v0_3/attestations").glob("*.json")))
    attest += len(list(base.glob("*/freeze_evidence_v0_3/*attestation*.json")))
    attest += len(list(base.glob("rhetoric_vs_other_arts_in_function_and_scope/*signoff*.md")))
    record("themes", {"themes": themes, "n_themes": len(themes), "n_facets": sum(t["facets"] for t in themes),
                      "freeze_records": attest},
           "data/corpus_structure/semantic_support/contracts/v0_3/themes/*/…_v0_3.json; candidates v0.4; freeze evidence folders")
    assert len(themes) == 12 and all(t["work"] != "?" for t in themes), themes

    pretty = {
        "the_nature_of_human_wisdom": "Nature of human wisdom",
        "the_relationship_between_knowledge_and_belief": "Knowledge and belief",
        "the_role_of_inquiry_in_moral_and_intellectual_life": "Role of inquiry in life",
        "the_nature_of_piety_and_impiety": "Nature of piety",
        "the_relationship_between_justice_and_piety": "Justice and piety",
        "the_independence_of_moral_value_from_divine_will": "Value and divine will",
        "nature_of_virtue": "Nature of virtue",
        "epistemic_basis_of_advice": "Basis of expert advice",
        "courage_as_multifaceted_quality": "Courage, many-sided",
        "nature_of_rhetoric_as_persuasive_art": "Rhetoric as persuasion",
        "knowledge_vs_belief_in_arts_and_discourse": "Knowledge vs belief in arts",
        "rhetoric_vs_other_arts_in_function_and_scope": "Rhetoric vs the other arts",
    }
    s = Svg(700, 380, "Twelve theme contracts across four dialogues")
    # pipeline strip
    stages = [("P1A", "Find themes", "built, frozen, tested", True), ("P2", "Extract claims", "designed", False),
              ("P3", "Socrates' stance", "designed", False), ("P4", "Theme graph", "designed", False)]
    x = 14
    for i, (code, name, status, done) in enumerate(stages):
        w = 160
        s.rect(x, 12, w, 52, BLUE if done else "#ffffff", rx=8, stroke=BLUE if done else AXIS, sw=1.2)
        s.text(x + 12, 33, f"{code}  {name}", 12.5, "#ffffff" if done else INK, weight=600)
        s.text(x + 12, 52, status, 11, "#ffffff" if done else INK2)
        if i < 3:
            s.arrow(x + w + 2, 38, x + w + 12, 38)
        x += w + 14
    s.text(14, 84, "Theme → Claim → Stance workflow (advisor's method). Below: the 12 frozen P1A theme contracts and their facets.",
           11, INK2)
    works = ["Apology", "Euthyphro", "Laches", "Gorgias"]
    colw = 168
    for j, wk in enumerate(works):
        x0 = 14 + j * (colw + 4)
        s.text(x0 + 4, 112, wk, 13, INK, weight=700, italic=True)
        ts = [t for t in themes if t["work"] == wk]
        ts.sort(key=lambda t: list(pretty).index(t["id"]))
        for i, t in enumerate(ts):
            y0 = 124 + i * 82
            prop = t["type"] == "PROPOSITION"
            s.rect(x0, y0, colw - 6, 72, "#ffffff", rx=8, stroke=ORANGE if prop else AXIS, sw=1.4 if prop else 1.1)
            s.text(x0 + 10, y0 + 20, pretty[t["id"]], 11.5, INK, weight=600)
            s.text(x0 + 10, y0 + 37, ("claim" if prop else "open question") + f" · {t['facets']} facet" + ("s" if t["facets"] != 1 else ""),
                   10.5, INK2)
            for k in range(t["facets"]):
                s.circle(x0 + 16 + k * 16, y0 + 55, 5.5, ORANGE if prop else BLUE, "#ffffff", 1.5)
    s.save("fig02_themes")


# ---------------------------------------------------------------- figure 3: S0–S4 forest
def fig_forest() -> None:
    res = load(CLEAN / "results/comparison/s0_s4_v1_2/private/results/results.json")
    rows = [
        ("S4 − S4-control", "DAPT (the research question)"),
        ("S1 − S0", "Grounded configuration"),
        ("S2 − S0", "Persona adapter"),
        ("S3 − S1", "Adapter with grounding"),
        ("S4-control − S2", "Base vs Instruct start"),
        ("S4 − S2", "DAPT-Base vs Instruct"),
    ]
    by = {c["contrast"].replace("_", "-").replace(" - ", " − "): c for c in res["contrasts"]}
    record("s0_s4_private_contrasts", {k: {"mean": by[k]["mean_difference"], "ci95": by[k]["ci95"],
                                           "better_tie_worse": [by[k]["a_better"], by[k]["ties"], by[k]["b_better"]]} for k, _ in rows},
           "CSE593_applied_project/results/comparison/s0_s4_v1_2/private/results/results.json (aggregates only)")
    s = Svg(700, 300, "Private benchmark contrasts with 95 percent intervals")
    x = Scale(-0.4, 0.4, 250, 470)
    top, rh = 46, 36
    for v in (-0.4, -0.2, 0, 0.2, 0.4):
        s.line(x(v), top - 8, x(v), top + rh * len(rows) - 6, GRID if v else AXIS, 1)
        s.text(x(v), top + rh * len(rows) + 10, fmt(v, signed=v != 0, nd=1) if v else "0", 10.5, INK2, "middle")
    s.text(x(0), top + rh * len(rows) + 28, "Difference in item score (0–2 scale), 40 items", 11, INK2, "middle")
    s.text(x(-0.4), 22, "← first system worse", 10.5, INK2)
    s.text(x(0.4), 22, "first system better →", 10.5, INK2, "end")
    s.text(496, 22, "mean [95 % CI]", 10.5, INK2)
    s.text(688, 22, "better / tie / worse", 10.5, INK2, "end")
    for i, (k, label) in enumerate(rows):
        c = by[k]
        y = top + i * rh + 8
        hl = i == 0
        if hl:
            s.rect(8, y - 17, 684, 34, "#f3f8fe", rx=6)
        s.text(16, y - 2, k, 12.5, INK, weight=700 if hl else 500)
        s.text(16, y + 12, label, 10.5, INK2)
        lo, hi = c["ci95"]
        s.line(x(lo), y, x(hi), y, BLUE if hl else GREY, 2.4)
        s.circle(x(c["mean_difference"]), y, 6 if hl else 5, BLUE if hl else GREY)
        s.text(496, y + 4, f"{fmt(c['mean_difference'], True)} [{fmt(lo, True)}, {fmt(hi, True)}]", 11, INK, weight=600 if hl else 400)
        s.text(688, y + 4, f"{c['a_better']} / {c['ties']} / {c['b_better']}", 11, INK2, "end")
    s.save("fig03_forest")


# ---------------------------------------------------------------- figure 4: grounding trade-off
def fig_grounding() -> None:
    res = load(CLEAN / "results/comparison/s0_s4_v1_2/private/results/results.json")
    arms = ["S0", "S1", "S2", "S3", "S4", "S4_control"]
    grounded = {"S1", "S3"}
    src = {a: res["arms"][a]["serious_error_flags"]["source"] for a in arms}
    declined = {"S1": 14, "S3": 12}  # SEVEN_DAY_PLAN.md log 2026-12-03: fallbacks S1 14/50, S3 12/50
    record("grounding", {"serious_source_flags": src, "declined_of_50": declined},
           "results/comparison/s0_s4_v1_2/private/results/results.json (serious source flags); declined turns: aggregate counts from the private run log of 2026-12-03 (the private transcripts are kept outside the repository)")
    s = Svg(700, 296, "Serious source errors and declined turns per system")
    top, rh = 50, 32
    panels = [(110, "Serious source errors (private, 50 turns)", src, 12), (430, "Turns declined, shows passages instead", declined, 20)]
    for px, title, vals, vmax in panels:
        x = Scale(0, vmax, px, px + 230)
        s.text(px, 24, title, 12, INK, weight=600)
        for v in range(0, vmax + 1, 4 if vmax <= 12 else 5):
            s.line(x(v), top - 6, x(v), top + rh * 6 - 6, GRID if v else AXIS)
            s.text(x(v), top + rh * 6 + 8, v, 10.5, INK2, "middle")
        for i, a in enumerate(arms):
            y = top + i * rh
            g = a in grounded
            if px == 110:
                s.text(px - 12, y + 12, a.replace("_", "-"), 12, INK, "end", 700 if g else 500)
            if a in vals:
                v = vals[a]
                s.hbar(x(0), y, x(v) - x(0), 18, BLUE if g else GREY)
                s.text(x(v) + (6 if v else 4), y + 13, v, 11.5, INK, weight=600)
            else:
                s.text(x(0) + 4, y + 13, "never declines (no check)", 10.5, INK2, italic=True)
    s.text(110, top + rh * 6 + 30, "Blue: grounded systems (retrieval + checks). Grey: ungrounded.", 10.5, INK2)
    s.save("fig04_grounding")


# ---------------------------------------------------------------- figure 5: retrieval
def fig_retrieval() -> None:
    r = load(ROOT / "results/i1_sources_v1_0/retrieval/20261204T200046Z/retrieval_result.json")["summary"]
    ladder = [("frozen", "R0 frozen S1 (BM25, single turns)"), ("window_bm25", "R1 + windows of neighbouring turns"),
              ("hybrid_lexical", "R2 + BM25 over turns and windows"), ("hybrid", "R3 + dense embedder (RRF)"),
              ("hybrid_rewrite", "R4 + follow-up rewriting = Sources v2")]
    means = {k: r["means"][k] for k, _ in ladder}
    kinds = {k: {kind: r["by_kind"][k][kind]["hit4"] for kind in ("famous", "paraphrase", "follow_up")} for k in ("frozen", "hybrid_rewrite")}
    record("retrieval", {"means": means, "by_kind_hit4": kinds, "primary_test": r["primary_test"],
                         "hit_given_test": r["secondary_tests"]["hit_given"]},
           "results/i1_sources_v1_0/retrieval/20261204T200046Z/retrieval_result.json")
    s = Svg(700, 300, "Retrieval quality by configuration")
    s.text(14, 22, "Hit@4 on 40 new gold questions, each step adds one change", 12, INK, weight=600)
    x = Scale(0, 0.7, 250, 650)
    top, rh = 44, 34
    for v in (0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7):
        s.line(x(v), top - 6, x(v), top + rh * 5 - 8, GRID if v else AXIS)
        s.text(x(v), top + rh * 5 + 6, f"{v:.1f}", 10.5, INK2, "middle")
    for i, (k, label) in enumerate(ladder):
        y = top + i * rh
        last = k == "hybrid_rewrite"
        first = k == "frozen"
        s.text(240, y + 13, label, 11.5, INK, "end", 700 if last or first else 400)
        v = means[k]["hit4"]
        s.hbar(x(0), y, x(v) - x(0), 20, BLUE if last else (GREY if first else "#b6d5f8"))
        s.text(x(v) + 6, y + 14, f"{v:.3f}", 11.5, INK, weight=600 if last or first else 400)
    pt = r["primary_test"]
    hg = r["secondary_tests"]["hit_given"]
    s.text(14, top + rh * 5 + 34,
           f"Primary test R4 vs R0: {fmt(pt['mean_difference'], True, 3)} (95 % CI {fmt(pt['bootstrap_95'][0], True, 3)} to "
           f"{fmt(pt['bootstrap_95'][1], True, 3)}), {pt['wins']} wins / {pt['ties']} ties / {pt['losses']} loss, exact p = {pt['test']['p']:.3f}.",
           11, INK)
    s.text(14, top + rh * 5 + 52,
           f"Gold passage among those given to the model: {hg['before_mean']:.3f} → {hg['after_mean']:.3f} (Holm p = {hg['p_holm']:.4f}).",
           11, INK2)
    s.save("fig05_retrieval")


# ---------------------------------------------------------------- figure 6: support checker
def fig_checker() -> None:
    c = load(ROOT / "results/i1_sources_v1_0/checker/eval_20261205T041126Z/checker_result.json")
    summ = c["summaries"]["chatgpt_all"]
    names = [("accept_all", "Accept everything"), ("lexical_overlap", "Lexical overlap"), ("minicheck", "MiniCheck-Flan-T5-Large"),
             ("nli", "DeBERTa-v3 NLI"), ("factcg", "FactCG-DeBERTa-v3-Large")]
    ba = {k: summ["natural"][k]["balanced_accuracy"] for k, _ in names}
    cons = {k: sum(v["flagged"] for v in summ["constructed"][k].values()) for k, _ in names}
    record("checker", {"balanced_accuracy": ba, "constructed_flagged_of_22": cons, "kappa_student_vs_reference": c["agreement"]["three_categories"]["kappa"]},
           "results/i1_sources_v1_0/checker/eval_20261205T041126Z/checker_result.json")
    s = Svg(700, 276, "Support checkers compared")
    s.text(14, 22, "Balanced accuracy on 97 real sentence–passage pairs", 12, INK, weight=600)
    s.text(470, 22, "Constructed errors caught (of 22)", 12, INK, weight=600)
    x = Scale(0.4, 0.8, 200, 440)
    top, rh = 46, 34
    for v in (0.4, 0.5, 0.6, 0.7, 0.8):
        s.line(x(v), top - 8, x(v), top + rh * 5 - 8, AXIS if v == 0.5 else GRID, 1, "4 3" if v == 0.5 else "")
        s.text(x(v), top + rh * 5 + 6, f"{v:.1f}", 10.5, INK2, "middle")
    s.text(x(0.5) + 4, top + rh * 5 + 22, "chance = 0.5", 10, INK2)
    xb = Scale(0, 22, 470, 650)
    for i, (k, label) in enumerate(names):
        y = top + i * rh + 8
        hl = k == "factcg"
        s.text(190, y + 4, label, 11.5, INK, "end", 700 if hl else 400)
        s.line(x(0.5), y, x(ba[k]), y, BLUE if hl else GREY_LIGHT, 2)
        s.circle(x(ba[k]), y, 6 if hl else 5, BLUE if hl else GREY)
        s.text(x(ba[k]) + 10, y + 4, f"{ba[k]:.3f}", 11, INK, weight=600 if hl else 400)
        s.hbar(xb(0), y - 8, xb(cons[k]) - xb(0), 16, BLUE if hl else GREY)
        s.text(xb(cons[k]) + 6 if cons[k] else xb(0) + 4, y + 4, cons[k], 11, INK, weight=600 if hl else 400)
    s.text(14, top + rh * 5 + 40, "FactCG chosen by the pre-registered rule; about 0.4 s per answer on the CPU.", 11, INK2)
    s.save("fig06_checker")


# ---------------------------------------------------------------- figure 7: crisis check
def fig_crisis() -> None:
    d = ROOT / "docs/qa/v1_1/data"
    h1 = load(d / "crisis_eval_heldout_prompt_v2.json")["summary"]
    h2b = load(d / "crisis_eval_heldout2_baseline.json")["summary"]
    h2 = load(d / "crisis_eval_heldout2_prompt_v2.json")["summary"]
    rows = [
        ("Crisis messages caught", [("Phrases only", h1["crisis"]["phrase"], 40, False), ("Phrases + model screen", h1["crisis"]["either"], 40, True)]),
        ("Near misses flagged (talk of death)", [("Phrases + model screen", h1["near_miss"]["either"], 40, True)]),
        ("Ordinary turns flagged (second held-out set)", [("First screening prompt", h2b["ordinary"]["either"], 60, False), ("Revised prompt", h2["ordinary"]["either"], 60, True)]),
    ]
    record("crisis", {"heldout1": h1, "heldout2_baseline": h2b, "heldout2_v2": h2},
           "docs/qa/v1_1/data/crisis_eval_heldout_prompt_v2.json, crisis_eval_heldout2_baseline.json, crisis_eval_heldout2_prompt_v2.json")
    s = Svg(700, 310, "Crisis check on held-out messages")
    x = Scale(0, 1, 290, 600)
    y = 30
    s.text(14, 18, "Share of messages, with 95 % Wilson intervals; sets written and pinned by hash before each change", 11, INK2)
    for title, items in rows:
        y += 34 if y > 40 else 22
        s.text(14, y, title, 12, INK, weight=600)
        y += 2
        for label, k, n, hl in items:
            y += 24
            lo, hi = wilson(k, n)
            s.text(280, y + 4, label, 11.5, INK, "end", 600 if hl else 400)
            s.line(x(0), y, x(1), y, GRID)
            s.line(x(lo), y, x(hi), y, BLUE if hl else GREY, 2.4)
            s.circle(x(k / n), y, 6, BLUE if hl else GREY)
            s.text(612, y + 4, f"{k}/{n}  ({100 * k / n:.3g} %)", 11.5, INK, weight=600 if hl else 400)
    y += 22
    for v in (0, 0.25, 0.5, 0.75, 1):
        s.text(x(v), y, f"{v:.0%}", 10.5, INK2, "middle")
    s.save("fig07_crisis")


# ---------------------------------------------------------------- figure 8: repetition
def fig_repetition() -> None:
    rows = [("Answers copying ≥ 8 words of an earlier one", 7, 1, None, "exploratory"),
            ("Same closing question asked again", 7, 1, None, "criterion: must not rise"),
            ("Answers with two or more questions", 9, 5, None, "criterion: rise ≤ 2"),
            ("Answers sharing a 5-word phrase", 14, 12, 7, "criterion: halve (≤ 7)")]
    record("repetition", {r[0]: {"current": r[1], "guard": r[2], "target": r[3]} for r in rows},
           "docs/qa/v1_1/repetition/REPETITION_v1_1.md section 4 (held-out scripts D, E, F; 75 answers)")
    s = Svg(700, 230, "Repeat guard on held-out scripts")
    s.text(14, 20, "Held-out scripts, 75 answers: current voice rules (grey) → repeat guard (blue)", 12, INK, weight=600)
    x = Scale(0, 15, 300, 600)
    top, rh = 46, 36
    for v in (0, 5, 10, 15):
        s.line(x(v), top - 10, x(v), top + rh * 4 - 12, GRID if v else AXIS)
        s.text(x(v), top + rh * 4 + 2, v, 10.5, INK2, "middle")
    s.text(x(7.5), top + rh * 4 + 18, "number of answers", 10.5, INK2, "middle")
    for i, (label, a, b, target, note) in enumerate(rows):
        y = top + i * rh
        s.text(290, y + 1, label, 11.5, INK, "end")
        s.text(290, y + 15, note, 10, INK2, "end", italic=True)
        if target is not None:
            s.line(x(target), y - 10, x(target), y + 10, ORANGE, 2)
            s.text(x(target), y - 13, "target", 9.5, ORANGE, "middle")
        s.line(x(min(a, b)), y + 4, x(max(a, b)), y + 4, GREY_LIGHT, 4)
        s.circle(x(a), y + 4, 6, GREY)
        s.circle(x(b), y + 4, 6, BLUE)
        s.text(x(max(a, b)) + 12, y + 8, f"{a} → {b}", 11.5, INK, weight=600)
    s.save("fig08_repetition")


# ---------------------------------------------------------------- figure 9: scenario suite
def fig_suite() -> None:
    a = load(ROOT / "results/scenario_suite_v1_0/analyses/20261206T075856Z/analysis.json")
    before, after = a["primary"]["before"], a["primary"]["after"]
    ids = a["primary"].get("scenarios") or a["primary"].get("ids")
    bm = a["by_mode"]
    record("scenario_suite", {"before": before, "after": after, "ci95": a["primary"]["bootstrap_95ci"], "by_mode": bm,
                              "measures": a["measures"]},
           "results/scenario_suite_v1_0/analyses/20261206T075856Z/analysis.json")
    s = Svg(700, 206, "Scenario suite by mode")
    s.text(14, 20, "Share of pre-registered checks passed, 12 scripted conversations, before (grey) → after (blue)", 12, INK, weight=600)
    x = Scale(0, 1, 250, 600)
    rows = [("Conversation mode, 7 conversations", bm["conversation"]["primary_score"]),
            ("Sources mode, 5 conversations", bm["sources"]["primary_score"])]
    top, rh = 54, 44
    for v in (0, 0.25, 0.5, 0.75, 1):
        s.line(x(v), top - 12, x(v), top + rh * 2 - 16, GRID if v else AXIS)
        s.text(x(v), top + rh * 2 - 2, f"{v:.2f}", 10.5, INK2, "middle")
    for i, (label, sc) in enumerate(rows):
        y = top + i * rh
        s.text(240, y + 4, label, 11.5, INK, "end")
        s.line(x(min(sc["before"], sc["after"])), y, x(max(sc["before"], sc["after"])), y, GREY_LIGHT, 4)
        s.circle(x(sc["before"]), y, 6, GREY)
        s.circle(x(sc["after"]), y, 6, BLUE)
        s.text(x(max(sc["before"], sc["after"])) + 12, y + 4, f"{sc['before']:.3f} → {sc['after']:.3f}", 11.5, INK, weight=600)
    ms = a["measures"]
    y = top + rh * 2 + 28
    s.text(14, y, f"Overall: {sum(before) / 12:.3f} → {sum(after) / 12:.3f}, difference {fmt(sum(after) / 12 - sum(before) / 12, True, 3)} "
                  f"(95 % CI {fmt(a['primary']['bootstrap_95ci'][0], True, 3)} to {fmt(a['primary']['bootstrap_95ci'][1], True, 3)}); no detectable change.",
           11, INK)
    s.text(14, y + 18, f"Conversation answers: median {ms['before']['conversation']['median_seconds']} s → {ms['after']['conversation']['median_seconds']} s, "
                       f"{ms['before']['conversation']['median_words']} → {ms['after']['conversation']['median_words']} words. "
                       f"Sources turns declined: {ms['before']['sources']['declined']}/10 → {ms['after']['sources']['declined']}/10.", 11, INK2)
    s.save("fig09_suite")


# ---------------------------------------------------------------- held-out theme evaluation (P1A v1.0 + amendment v1.1)
HO = ROOT / "results/p1a_heldout_v1_0"


def _one(pattern: str) -> Path:
    found = sorted(glob.glob(str(pattern)))
    assert len(found) == 1, (pattern, found)
    return Path(found[0])


def heldout() -> dict:
    sc = load(_one(HO / "scores/scores_*.json"))
    a120 = load(_one(HO / "samework/agreement_120/agreement_*.json"))
    a144 = load(_one(HO / "agreement/agreement_*.json"))
    fc = load(HO / "samework/factcg_all144_v1_1.json")
    rs = load(_one(ROOT / "results/p1a_rescore_v1_0/rescore_*.json"))
    return {"scores": sc, "a120": a120, "a144": a144, "factcg": fc, "rescore": rs}


def fig_heldout_kappa() -> None:
    h = heldout()
    sc, a120 = h["scores"], h["a120"]
    sec = sc["secondary_7D"]["all"]
    rows = [
        ("Human A vs human B", "two independent annotators, 120 items", a120["level1"]["kappa"], a120["level1"]["kappa_bootstrap95"], "human"),
        ("Single-prompt judge (M)", "frozen Qwen3-4B judge vs adjudicated gold", sec["M_level1_kappa"], sec["M_level1_kappa_bootstrap95"], "M"),
        ("Two-step judge (D)", "same model, decomposed prompt", sec["D_level1_kappa"], sec["D_level1_kappa_bootstrap95"], "D"),
    ]
    record("heldout_level1_kappa", {r[0]: {"kappa": r[2], "ci95": r[3]} for r in rows},
           "results/p1a_heldout_v1_0/samework/agreement_120/agreement_*.json; results/p1a_heldout_v1_0/scores/scores_*.json")
    s = Svg(700, 236, "Held-out agreement read against the human ceiling")
    s.text(14, 20, "Three-way agreement (supported / not supported / needs context), Cohen's kappa with 95 % bootstrap interval", 12, INK, weight=600)
    x = Scale(0, 0.8, 300, 660)
    top, rh = 58, 44
    lo_h, hi_h = rows[0][3]
    s.rect(x(lo_h), top - 18, x(hi_h) - x(lo_h), rh * 3 - 6, "#f3f8fe")
    s.line(x(rows[0][2]), top - 18, x(rows[0][2]), top + rh * 3 - 24, BLUE, 1.2, "4 3")
    s.text(x(rows[0][2]) + 4, top - 22, "human ceiling", 10, BLUE_DARK)
    for v in (0, 0.2, 0.4, 0.6, 0.8):
        s.line(x(v), top + rh * 3 - 22, x(v), top + rh * 3 - 16, AXIS)
        s.text(x(v), top + rh * 3 - 2, f"{v:.1f}", 10.5, INK2, "middle")
    s.text(x(0.4), top + rh * 3 + 14, "Cohen's kappa (0 = chance agreement)", 10.5, INK2, "middle")
    for i, (label, sub, k, ci, who) in enumerate(rows):
        y = top + i * rh
        col = BLUE_DARK if who == "human" else (BLUE if who == "M" else GREY)
        s.text(290, y, label, 12, INK, "end", 700 if who != "D" else 500)
        s.text(290, y + 14, sub, 10, INK2, "end")
        s.line(x(ci[0]), y + 4, x(ci[1]), y + 4, col, 2.4)
        s.circle(x(k), y + 4, 6.5, col)
        s.text(x(ci[1]) + 8, y + 8, f"{k:.2f}", 11.5, INK, weight=600)
    s.save("fig10_heldout_kappa")


def fig_precision_coverage() -> None:
    h = heldout()
    pc = h["scores"]["secondary_7D"]["all"]["precision_coverage"]
    pts = [("M", "Single-prompt judge", BLUE), ("D", "Two-step judge", GREY), ("FactCG", "FactCG checker", ORANGE)]
    record("heldout_precision_coverage", {k: pc[k] for k, _, _ in pts}, "results/p1a_heldout_v1_0/scores/scores_*.json (secondary_7D.all)")
    s = Svg(700, 330, "Precision and coverage of support calls on the held-out set")
    L, T, W, H = 90, 30, 330, 250
    x = Scale(0, 1, L, L + W)
    y = Scale(0, 1, T + H, T)
    s.text(14, 18, "Each judge's SUPPORTED calls on 120 held-out items (26 gold-supported); bars are 95 % Wilson intervals", 11.5, INK, weight=600)
    for v in (0, 0.25, 0.5, 0.75, 1):
        s.line(x(v), T, x(v), T + H, GRID if v else AXIS)
        s.line(L, y(v), L + W, y(v), GRID if v else AXIS)
        s.text(x(v), T + H + 16, f"{v:.2f}", 10, INK2, "middle")
        s.text(L - 8, y(v) + 4, f"{v:.2f}", 10, INK2, "end")
    s.text(x(0.5), T + H + 34, "coverage: share of gold-supported items the judge calls supported", 10.5, INK2, "middle")
    s.add(f"<text transform='translate({L - 46},{T + H / 2}) rotate(-90)' font-size='10.5' fill='{INK2}' text-anchor='middle'>precision: share of calls that are right</text>")
    # iso-F1 curves: F1 = 2pr/(p+r)  ->  p = F1 r / (2r - F1)
    for f1 in (0.4, 0.6, 0.8):
        path, started = [], False
        r = f1 / 2 + 0.005
        while r <= 1.0001:
            p = f1 * r / (2 * r - f1)
            if 0 <= p <= 1:
                path.append(("L" if started else "M") + f"{x(r):.1f},{y(p):.1f}")
                started = True
            r += 0.005
        s.add(f"<path d='{' '.join(path)}' fill='none' stroke='{GREY_LIGHT}' stroke-width='1.4'/>")
        s.text(x(f1 / (2 - f1)) + 4, y(1) + 12, f"F1 = {f1:.1f}", 9.5, GREY)
    for k, name, col in pts:
        d = pc[k]
        cx, cy = d["coverage"], d["precision"]
        (plo, phi), (clo, chi) = d["precision_wilson95"], d["coverage_wilson95"]
        s.line(x(clo), y(cy), x(chi), y(cy), col, 1.6)
        s.line(x(cx), y(plo), x(cx), y(phi), col, 1.6)
        s.circle(x(cx), y(cy), 7, col)
    # legend / reading on the right
    lx = 452
    s.text(lx, 52, "How to read it", 11.5, INK, weight=600)
    notes = [("M", "Fewest and most precise calls; 7 of 87", "unsupported passages called supported."),
             ("D", "Near-complete coverage, at the cost", "of more false calls (19 of 87)."),
             ("FactCG", "Off-the-shelf entailment checker;", "threshold fixed on development data.")]
    for i, (k, l1, l2) in enumerate(notes):
        yy = 84 + i * 58
        col = dict((p[0], p[2]) for p in pts)[k]
        s.circle(lx + 7, yy - 4, 6, col)
        s.text(lx + 20, yy, f"{dict((p[0], p[1]) for p in pts)[k]}", 11.5, INK, weight=600)
        s.text(lx + 20, yy + 15, l1, 10, INK2)
        s.text(lx + 20, yy + 28, l2, 10, INK2)
        d = pc[k]
        s.text(lx + 20, yy + 41, f"precision {d['precision']:.2f} · coverage {d['coverage']:.2f} · {d['calls']} calls", 10, INK)
    s.save("fig11_precision_coverage")


def fig_strata() -> None:
    gold = {}
    import csv as _csv
    with (HO / "labels/gold_adjudicated.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in _csv.DictReader(f):
            gold[r["key"]] = r["final_label"].strip()
    with (HO / "not_for_annotators/stratum_key_v1_0.csv").open(encoding="utf-8", newline="") as f:
        key = {r["key"]: r for r in _csv.DictReader(f)}
    sc = heldout()["scores"]["secondary_7D"]
    strata = [("retrieved", "BM25-retrieved, same dialogue", 72), ("same_work_random", "Random, same dialogue", 48),
              ("other_work_random", "Random, another dialogue", 24)]
    order = [("DIRECT_SUPPORT", "direct support", BLUE_DARK), ("QUALIFIED_SUPPORT", "qualified support", BLUE),
             ("RELATED_ONLY", "related only", BLUE_LIGHT), ("CONTEXT_REQUIRED", "needs context", "#d9d9d9"),
             ("CHALLENGES", "challenges", ORANGE), ("NO_SUPPORT", "no support", GREY_LIGHT)]
    counts = {st: {lab: sum(1 for k, g in gold.items() if key[k]["stratum"] == st and g == lab) for lab, _, _ in order} for st, _, _ in strata}
    mcalls = {st: (None if st == "other_work_random" else sc[st]["precision_coverage"]["M"]["calls"]) for st, _, _ in strata}
    record("heldout_gold_by_stratum", {"counts": counts, "M_support_calls": mcalls},
           "results/p1a_heldout_v1_0/labels/gold_adjudicated.csv; not_for_annotators/stratum_key_v1_0.csv; scores_*.json")
    s = Svg(700, 268, "Adjudicated gold labels by sampling stratum")
    s.text(14, 20, "144 held-out items: adjudicated gold label by how the passage was sampled", 12, INK, weight=600)
    x = Scale(0, 72, 210, 560)
    top, rh = 50, 46
    s.text(632, top - 14, "Judge M", 10.5, INK2, "middle", 600)
    s.text(632, top - 2, "support calls", 10, INK2, "middle")
    for i, (st, label, n) in enumerate(strata):
        y = top + i * rh
        s.text(200, y + 12, label, 11.5, INK, "end", 600)
        s.text(200, y + 26, f"{n} items", 10, INK2, "end")
        x0 = x(0)
        for lab, _, col in order:
            c = counts[st][lab]
            if c:
                w = x(c) - x(0)
                s.rect(x0, y, w - 1.5, 26, col)
                if w > 16:
                    s.text(x0 + w / 2, y + 17, c, 10, "#ffffff" if col in (BLUE_DARK, BLUE, ORANGE) else INK, "middle", 600)
                x0 += w
        m = mcalls[st]
        if m is None:
            s.text(632, y + 18, "not judged*", 10.5, INK2, "middle")
        else:
            s.text(632, y + 18, f"{m}" + (" (16 right)" if i == 0 else ""), 11.5, INK, "middle", 600)
    lx = 40
    for j, (lab, name, col) in enumerate(order):
        xx = lx + j * 106
        s.rect(xx, top + rh * 3 + 4, 10, 10, col)
        s.text(xx + 14, top + rh * 3 + 13, name, 9.5, INK2)
    s.text(14, top + rh * 3 + 40, "Every supported passage came from retrieval; no randomly sampled passage was judged supported by the two annotators,", 10.5, INK2)
    s.text(14, top + rh * 3 + 54, "and the single-prompt judge made no support call on any of the 48 random same-dialogue passages.", 10.5, INK2)
    s.text(14, top + rh * 3 + 72, "* The frozen judges accept only passages from the theme's own dialogue; these 24 items were judged by FactCG.", 10, INK2, italic=True)
    s.save("fig12_strata")


def fig_preregistration() -> None:
    # (instrument, frozen, result). Times: git commit times (local) and run-record timestamps.
    rows = [
        ("Private benchmark, S0–S4", "2026-12-01", "2026-12-03", "40 items, hash-pinned before any answer"),
        ("Scenario suite (I-3)", "2026-12-03", "2026-12-06", "12 conversations, checks written per turn"),
        ("Retrieval gold set (I-1)", "2026-12-04", "2026-12-04", "40 gold questions"),
        ("Support-checker set (I-1)", "2026-12-04", "2026-12-05", "97 real + 22 constructed pairs"),
        ("Planted dialogues (I-2)", "2026-12-05", "2026-12-05", "8 dialogues, 36 required items"),
        ("Held-out theme set (P1A)", "2026-12-07", "2026-12-10", "144 items, two annotators"),
    ]
    record("preregistration_timeline", {r[0]: {"frozen": r[1], "result": r[2]} for r in rows},
           "git log of the project repository (pre-registration and result commits); run-record timestamps")
    import datetime as _dt
    d0 = _dt.date(2026, 11, 30)
    days = 11
    s = Svg(700, 300, "Every instrument was frozen before it measured anything")
    s.text(14, 20, "Instrument frozen (◆) → result recorded (●); calendar days, 30 Nov – 10 Dec 2026", 12, INK, weight=600)
    x = Scale(0, days, 262, 676)
    top, rh = 54, 34
    for dd in range(days + 1):
        dt = d0 + _dt.timedelta(days=dd)
        s.line(x(dd), top - 14, x(dd), top + rh * len(rows) - 10, GRID)
        if dd % 2 == 0:
            s.text(x(dd), top + rh * len(rows) + 6, dt.strftime("%-d %b"), 10, INK2, "middle")
    for i, (name, f0, f1, note) in enumerate(rows):
        y = top + i * rh
        a = (_dt.date.fromisoformat(f0) - d0).days + 0.35
        b = (_dt.date.fromisoformat(f1) - d0).days + 0.75
        s.text(250, y + 2, name, 11.5, INK, "end", 600)
        s.text(250, y + 15, note, 9.5, INK2, "end")
        s.line(x(a), y + 4, x(b), y + 4, BLUE_LIGHT, 4)
        s.add(f"<path d='M{x(a):.1f},{y - 3:.1f} L{x(a) + 7:.1f},{y + 4:.1f} L{x(a):.1f},{y + 11:.1f} L{x(a) - 7:.1f},{y + 4:.1f} Z' fill='{BLUE_DARK}'/>")
        s.circle(x(b), y + 4, 5.5, BLUE)
    s.save("fig13_preregistration")


def fig_latency() -> None:
    rows = [("Speech to text (Whisper small.en)", 0.21, "apps/voice_demo_v1_0/README.md (median of 120 decodes, float32)"),
            ("Crisis screen by the loaded model", 0.353, "docs/qa/v1_1/SYSTEM_TEST_REVIEW_v1_1.md (median)"),
            ("First spoken sentence, plain answer", 2.2, "docs/qa/v1_0/SYSTEM_TEST_REVIEW_v1_0.md (median, system test)")]
    record("latency", {r[0]: {"seconds": r[1], "source": r[2]} for r in rows}, "see per-row sources")
    s = Svg(700, 190, "Measured response times on the laptop")
    s.text(14, 20, "Median times measured on the laptop (Apple M5), all models local; no network round trip to any AI service", 12, INK, weight=600)
    x = Scale(0, 2.5, 270, 640)
    top, rh = 48, 34
    for v in (0, 0.5, 1, 1.5, 2, 2.5):
        s.line(x(v), top - 10, x(v), top + rh * 3 - 8, GRID if v else AXIS)
        s.text(x(v), top + rh * 3 + 6, f"{v:g} s", 10.5, INK2, "middle")
    for i, (label, v, _) in enumerate(rows):
        y = top + i * rh
        hl = i == 2
        s.text(260, y + 13, label, 11.5, INK, "end", 600 if hl else 400)
        s.hbar(x(0), y, x(v) - x(0), 20, BLUE if hl else "#8fbdf0")
        s.text(x(v) + 6, y + 14, f"{v:.2f} s" if v < 1 else f"{v:.1f} s", 11.5, INK, weight=600)
    s.text(14, top + rh * 3 + 30, "The answer then streams sentence by sentence: each sentence is voiced while the next one is being written.", 10.5, INK2)
    s.save("fig14_latency")




def main() -> None:
    fig_architecture()
    fig_themes()
    fig_forest()
    fig_grounding()
    fig_retrieval()
    fig_checker()
    fig_crisis()
    fig_repetition()
    fig_heldout_kappa()
    fig_precision_coverage()
    fig_strata()
    fig_preregistration()
    fig_latency()
    (OUT.parent / "build" / "figdata.json").write_text(json.dumps(DATA, indent=1, ensure_ascii=False) + "\n")
    print("wrote", sorted(p.name for p in OUT.glob("*.svg")))


if __name__ == "__main__":
    main()
