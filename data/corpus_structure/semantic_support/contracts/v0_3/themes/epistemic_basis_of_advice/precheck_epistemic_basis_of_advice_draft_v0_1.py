#!/usr/bin/env python3
"""Narrow draft precheck. No passage-level semantic validation; no files modified."""
import hashlib
import itertools
import json
import sys
from pathlib import Path

THEME_DIR = Path(__file__).resolve().parent
REPO = Path(__file__).resolve().parents[7]
BASE = REPO / "data/corpus_structure/semantic_support/contracts/v0_3"
SRC_DIR = REPO / "data/corpus_structure/themes/candidates"
EXPECTED_POLICY_HASH = "d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d"
EXPECTED_V04_HASH = "45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1"
EXPECTED_V05_HASH = "c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a"
TARGET = "plato_laches_jowett_gutenberg_1584__theme_batch_001__theme_cand_v04_02"
DEFINITION = "The requirement that sound judgment in matters of education and character must be grounded in personal knowledge, not mere opinion or majority consensus."
checks = []

def check(name, condition):
    checks.append((name, bool(condition)))
    print(("PASS" if condition else "FAIL") + ": " + name)

def verified_json(path, expected_sha):
    raw = path.read_bytes()
    check("SHA256 exact: " + path.name, hashlib.sha256(raw).hexdigest() == expected_sha)
    return json.loads(raw)

def select_record(path, expected_hash):
    raw = path.read_bytes()
    check("SHA256 exact: " + path.name, hashlib.sha256(raw).hexdigest() == expected_hash)
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    found = [r for r in rows if r.get("candidate_id") == TARGET]
    check("Unique candidate record in " + path.name, len(found) == 1)
    return found[0]

def aggregate(s, relevance=None, theme_challenge=False, context_required=False):
    # Matches frozen global v0.3 precedence. Synthetic facet states only.
    if context_required: return "CONTEXT_REQUIRED"
    if theme_challenge or "CHALLENGED" in s: return "CHALLENGES"
    n = sum(v == "SUPPORTED" for v in s)
    if n == len(s): return "DIRECT_SUPPORT"
    if n > 0: return "QUALIFIED_SUPPORT"
    return {"RELATED":"RELATED_ONLY", "UNRELATED":"NO_SUPPORT"}[relevance]

def main():
    p=verified_json(BASE / "policy/p1a_v0_5_3_global_semantic_verification_policy_v0_3.json", EXPECTED_POLICY_HASH)
    a=select_record(SRC_DIR / "p1a_theme_candidates_v0.4_smoke.jsonl", EXPECTED_V04_HASH)
    b=select_record(SRC_DIR / "p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl", EXPECTED_V05_HASH)
    c=json.loads((THEME_DIR / "p1a_v0_5_3_theme_facet_contract_epistemic_basis_of_advice_draft_v0_1.json").read_text(encoding="utf-8"))
    check("Exact definition preserved in v0.4, v0.5 and contract",a["candidate_definition"]==b["candidate_definition"]==c["frozen_definition"]==DEFINITION)
    check("Candidate metadata stable across v0.4/v0.5",all(a[k]==b[k] for k in ["candidate_id","candidate_theme_label","source_id","work"]))
    check("Original candidate not falsely called approved",a["review_status"]=="UNREVIEWED" and c["source_candidate_reference"]["candidate_record_review_status_at_draft"]=="UNREVIEWED")
    check("Source records structurally valid",a["structural_validation"]=="STRUCTURALLY_VALID" and b["evidence_refinement_status"]=="STRUCTURALLY_VALID")
    check("Global policy hash referenced exactly",c["global_policy_reference"]["policy_sha256"]==EXPECTED_POLICY_HASH)
    check("Schema/version/ID correct",c["schema_name"]=="P1A_Evidence_v0.5.3_ThemeFacetContract" and c["schema_version"]=="v0.3" and c["theme_id"]=="epistemic_basis_of_advice")
    check("Theme type PROPOSITION recognized",c["theme_type"]=="PROPOSITION" and "PROPOSITION" in p["theme_types"])
    check("PROPOSITION supports all three facet judgments",p["theme_types"]["PROPOSITION"]["facet_relations"]==["SUPPORTED","CHALLENGED","NOT_ESTABLISHED"])
    check("Decisive facet challenges enabled",p["challenge_policy"]["PROPOSITION"]["facet_level_CHALLENGED_allowed"] is True)
    check("Proposition challenge condition prescribed by policy","any decisive obligation == CHALLENGED" in p["deterministic_aggregation"]["rules"]["CHALLENGES"])
    check("Three distinct required facets",[(f["facet_id"],f["facet_role"]) for f in c["facets"]]==[("F1","REQUIRED"),("F2","REQUIRED"),("F3","REQUIRED")])
    check("No false alternatives",c["alternative_groups"] == [] and c["nondecisive_facets"] == [])
    check("Three obligations map to F1/F2/F3",c["decisive_obligations"]==[{"obligation_id":"O1","type":"FACET","reference":"F1"},{"obligation_id":"O2","type":"FACET","reference":"F2"},{"obligation_id":"O3","type":"FACET","reference":"F3"}])
    check("Formula matches obligations",c["direct_support_formula"]=="F1 AND F2 AND F3")
    check("No approval/freeze state inside proposed JSON",not ({"human_signoff_status","freeze_status","approval_status","contract_state","approval_and_freeze"} & c.keys()))
    check("Provenance is development-informed only",c["provenance"]["development_exposure"]=="DEVELOPMENT_SET_INFORMED" and c["provenance"]["eligible_as_held_out_validation_evidence"] is False)
    check("Deterministic aggregation and no LLM override",p["deterministic_aggregation"]["final_label_source"]=="DETERMINISTIC_CODE_ONLY" and p["deterministic_aggregation"]["llm_may_not_override_final_label"] is True)
    check("Context gate reason-code rule",p["context_policy"]["record_invariants"]["when_CONTEXT_REQUIRED"]["context_reason_code"]=="EXACTLY_ONE_VALID_REASON_CODE")
    check("Exact-span evidence required",p["evidence_policy"]["SUPPORTED"]["evidence_span"]=="REQUIRED_EXACT_LITERAL_SUBSTRING" and p["evidence_policy"]["CHALLENGED"]["evidence_span"]=="REQUIRED_EXACT_LITERAL_SUBSTRING")

    count=0
    for s in itertools.product(["SUPPORTED","CHALLENGED","NOT_ESTABLISHED"],repeat=3):
        for challenge in [False,True]:
            if challenge or "CHALLENGED" in s: expected="CHALLENGES"
            elif all(x=="SUPPORTED" for x in s): expected="DIRECT_SUPPORT"
            elif "SUPPORTED" in s: expected="QUALIFIED_SUPPORT"
            else: expected=None
            if expected is not None:
                assert aggregate(s,theme_challenge=challenge)==expected, (s,challenge,expected)
                count+=1
            else:
                for rel, label in [("RELATED","RELATED_ONLY"),("UNRELATED","NO_SUPPORT")]:
                    assert aggregate(s,relevance=rel)==label, (s,rel,label)
                    count+=1
    for reason in p["context_policy"]["reason_codes"]:
        assert aggregate([],context_required=True)=="CONTEXT_REQUIRED"
        count+=1
    check("Synthetic state/precedence checks passed",count==61)
    # This is intentionally a small design precheck, NOT validation of any passage.
    failures=[x for x in checks if not x[1]]
    print("\nSUMMARY: %s; %s/%s structural checks; %s synthetic cases" % ("PASS" if not failures else "FAIL",len(checks)-len(failures),len(checks),count))
    print("SCOPE: Draft schema/reference/policy compatibility only; semantic judgments pending human review. No files modified.")
    return 0 if not failures else 1

if __name__ == "__main__":
    try: sys.exit(main())
    except Exception as exc:
        print("FAIL: precheck could not complete:",type(exc).__name__,exc,file=sys.stderr)
        sys.exit(2)
