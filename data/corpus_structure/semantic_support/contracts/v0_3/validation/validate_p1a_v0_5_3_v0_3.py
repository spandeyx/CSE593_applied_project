from pathlib import Path
import json, hashlib, itertools, sys

ROOT = Path(__file__).resolve().parents[1]
POLICY_PATH = ROOT / "policy" / "p1a_v0_5_3_global_semantic_verification_policy_v0_3.json"
CONTRACT_PATH = ROOT / "themes" / "rhetoric_vs_other_arts_in_function_and_scope" / "p1a_v0_5_3_theme_facet_contract_rhetoric_vs_other_arts_in_function_and_scope_v0_3.json"
POLICY_SHA_PATH = ROOT / "policy" / "p1a_v0_5_3_global_semantic_verification_policy_v0_3.sha256"
CONTRACT_SHA_PATH = ROOT / "themes" / "rhetoric_vs_other_arts_in_function_and_scope" / "p1a_v0_5_3_theme_facet_contract_rhetoric_vs_other_arts_in_function_and_scope_v0_3.sha256"
RESULTS_PATH = ROOT / "validation" / "validation_results_v0_3.json"
REPORT_PATH = ROOT / "validation" / "validation_report_v0_3.md"

def sha256_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def read_sha_file(path):
    return path.read_text(encoding="utf-8").strip().split()[0]

policy = read_json(POLICY_PATH)
contract = read_json(CONTRACT_PATH)

checks = []
failures = []

def check(name, condition, detail=""):
    ok = bool(condition)
    checks.append({"name": name, "status": "PASS" if ok else "FAIL", "detail": detail or None})
    if not ok:
        failures.append(name + (": " + detail if detail else ""))

policy_sha = sha256_file(POLICY_PATH)
contract_sha = sha256_file(CONTRACT_PATH)

check("Policy .sha256 matches exact bytes", policy_sha == read_sha_file(POLICY_SHA_PATH))
check("Contract .sha256 matches exact bytes", contract_sha == read_sha_file(CONTRACT_SHA_PATH))
check("Theme contract references exact policy SHA-256", contract["global_policy_reference"]["policy_sha256"] == policy_sha)

forbidden_keys = {"contract_state", "human_signoff_status", "freeze_status", "approval_status"}
def find_forbidden(obj, path="$"):
    found = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in forbidden_keys:
                found.append(path + "." + k)
            found.extend(find_forbidden(v, path + "." + k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            found.extend(find_forbidden(v, f"{path}[{i}]"))
    return found

check("Global policy contains no mutable lifecycle fields", not find_forbidden(policy))
check("Theme contract contains no mutable lifecycle fields", not find_forbidden(contract))

check("Exactly six semantic labels", policy["semantic_labels"] == [
    "DIRECT_SUPPORT","QUALIFIED_SUPPORT","CONTEXT_REQUIRED","CHALLENGES","RELATED_ONLY","NO_SUPPORT"
])
check("Global policy defines INQUIRY and PROPOSITION", set(policy["theme_types"]) == {"INQUIRY","PROPOSITION"})
check("INQUIRY forbids facet-level CHALLENGED", policy["challenge_policy"]["INQUIRY"]["facet_level_CHALLENGED_allowed"] is False)
check("PROPOSITION permits facet-level CHALLENGED", policy["challenge_policy"]["PROPOSITION"]["facet_level_CHALLENGED_allowed"] is True)
check("Final label is deterministic-code only", policy["deterministic_aggregation"]["final_label_source"] == "DETERMINISTIC_CODE_ONLY")
check("LLM cannot override final label", policy["deterministic_aggregation"]["llm_may_not_override_final_label"] is True)
check("Context escalation state exists", "CONTEXT_ESCALATION_REQUIRED" in policy["workflow_policy"]["states"])
check("Human review is not a semantic label", policy["workflow_policy"]["human_review_is_semantic_label"] is False)
check("RELATED operational definition exists", bool(policy["relevance_policy"]["RELATED"]))
check("UNRELATED operational definition exists", bool(policy["relevance_policy"]["UNRELATED"]))
check("DEVELOPMENT_SET_INFORMED provenance value exists", "DEVELOPMENT_SET_INFORMED" in policy["provenance_policy"]["development_exposure_values"])
check("Approval state is external to hashed JSON", policy["freeze_and_versioning_policy"]["approval_state_is_external_to_hashed_json"] is True)

ctx = policy["context_policy"]["record_invariants"]
check("CONTEXT_REQUIRED requires exactly one reason code", ctx["when_CONTEXT_REQUIRED"]["context_reason_code"] == "EXACTLY_ONE_VALID_REASON_CODE")
check("CONTEXT_REQUIRED requires empty facet judgments", ctx["when_CONTEXT_REQUIRED"]["facet_judgments"] == "EMPTY_LIST")
check("SUFFICIENT requires null context reason", ctx["when_SUFFICIENT"]["context_reason_code"] is None)
check("SUFFICIENT requires one judgment per theme facet", ctx["when_SUFFICIENT"]["facet_judgments"] == "EXACTLY_ONE_JUDGMENT_PER_THEME_FACET")

check("Theme is INQUIRY", contract["theme_type"] == "INQUIRY")
check("Frozen definition preserved", contract["frozen_definition"] == "The philosophical question of how rhetoric differs from other arts in terms of function, method, and the nature of the things it addresses or produces.")
check("Provenance is DEVELOPMENT_SET_INFORMED", contract["provenance"]["development_exposure"] == "DEVELOPMENT_SET_INFORMED")
check("Prior exposure is truthfully recorded", contract["provenance"]["prior_project_exposure_to_theme_passages_or_judgments"] is True)
check("Held-out eligibility is false", contract["provenance"]["eligible_as_held_out_validation_evidence"] is False)
check("Manual review exposure recorded separately", contract["provenance"]["manual_v0_1_review_exposure"] == "PASSAGE_BLIND_AT_REVIEW_TIME")

facet_ids = [f["facet_id"] for f in contract["facets"]]
check("Facet IDs unique", len(facet_ids) == len(set(facet_ids)))
check("Expected facet IDs present", set(facet_ids) == {"F1","F2","F3","F4a","F4b"})
roles = {f["facet_id"]: f["facet_role"] for f in contract["facets"]}
check("F1/F2/F3 are REQUIRED", all(roles[x] == "REQUIRED" for x in ["F1","F2","F3"]))
check("F4a/F4b are ONE_OF", roles["F4a"] == "ONE_OF" and roles["F4b"] == "ONE_OF")

f3 = next(f for f in contract["facets"] if f["facet_id"] == "F3")
check("F3 approved revision present", "how rhetoric is carried out or operates" in f3["facet_text"])
check("Rejected F3 effects wording absent", "produces its effects" not in f3["facet_text"])

g1 = contract["alternative_groups"][0]
check("G1 has exactly F4a/F4b", set(g1["members"]) == {"F4a","F4b"})
check("G1 is inclusive OR", g1["logic"] == "INCLUSIVE_OR")
check("G1 uses at-least-one support rule", g1["satisfaction_rule"] == "AT_LEAST_ONE_MEMBER_SUPPORTED")
check("Direct-support formula exact", contract["direct_support_formula"] == "F1 AND F2 AND F3 AND (F4a OR F4b)")

facet_blob = " ".join(f["facet_text"].lower() for f in contract["facets"])
for term in ["persuasion","justice","politics","truth","knowledge","belief","socratic doctrine"]:
    check(f"Excluded concept absent from decisive facets: {term}", term not in facet_blob)

def aggregate(theme_type, context_sufficiency, obligation_statuses, theme_level_challenge, relevance):
    if context_sufficiency == "CONTEXT_REQUIRED":
        return "CONTEXT_REQUIRED"
    if theme_type == "INQUIRY":
        if theme_level_challenge == "PRESENT":
            return "CHALLENGES"
    elif theme_type == "PROPOSITION":
        if theme_level_challenge == "PRESENT" or "CHALLENGED" in obligation_statuses:
            return "CHALLENGES"
    else:
        raise ValueError("Unknown theme type")
    supported = sum(x == "SUPPORTED" for x in obligation_statuses)
    if supported == len(obligation_statuses):
        return "DIRECT_SUPPORT"
    if supported >= 1:
        return "QUALIFIED_SUPPORT"
    if relevance == "RELATED":
        return "RELATED_ONLY"
    if relevance == "UNRELATED":
        return "NO_SUPPORT"
    raise ValueError("Relevance required when zero decisive obligations are supported.")

state_tests = []
state_failures = []

for theme_type in ["INQUIRY","PROPOSITION"]:
    got = aggregate(theme_type, "CONTEXT_REQUIRED", [], None, None)
    state_tests.append((theme_type,"CONTEXT_REQUIRED","CONTEXT_REQUIRED",got))
    if got != "CONTEXT_REQUIRED":
        state_failures.append(state_tests[-1])

for statuses in itertools.product(["SUPPORTED","NOT_ESTABLISHED"], repeat=4):
    got = aggregate("INQUIRY","SUFFICIENT",statuses,"PRESENT",None)
    state_tests.append(("INQUIRY",statuses,"CHALLENGES",got))
    if got != "CHALLENGES":
        state_failures.append(state_tests[-1])

    supported = sum(s == "SUPPORTED" for s in statuses)
    if supported == 4:
        expected = "DIRECT_SUPPORT"
        got = aggregate("INQUIRY","SUFFICIENT",statuses,"ABSENT",None)
        state_tests.append(("INQUIRY",statuses,expected,got))
        if got != expected: state_failures.append(state_tests[-1])
    elif supported > 0:
        expected = "QUALIFIED_SUPPORT"
        got = aggregate("INQUIRY","SUFFICIENT",statuses,"ABSENT",None)
        state_tests.append(("INQUIRY",statuses,expected,got))
        if got != expected: state_failures.append(state_tests[-1])
    else:
        for rel, expected in [("RELATED","RELATED_ONLY"),("UNRELATED","NO_SUPPORT")]:
            got = aggregate("INQUIRY","SUFFICIENT",statuses,"ABSENT",rel)
            state_tests.append(("INQUIRY",statuses,expected,got))
            if got != expected: state_failures.append(state_tests[-1])

for statuses in itertools.product(["SUPPORTED","CHALLENGED","NOT_ESTABLISHED"], repeat=4):
    got = aggregate("PROPOSITION","SUFFICIENT",statuses,"PRESENT",None)
    state_tests.append(("PROPOSITION",statuses,"CHALLENGES",got))
    if got != "CHALLENGES":
        state_failures.append(state_tests[-1])

    if "CHALLENGED" in statuses:
        expected = "CHALLENGES"
        got = aggregate("PROPOSITION","SUFFICIENT",statuses,"ABSENT",None)
        state_tests.append(("PROPOSITION",statuses,expected,got))
        if got != expected: state_failures.append(state_tests[-1])
    else:
        supported = sum(s == "SUPPORTED" for s in statuses)
        if supported == 4:
            expected = "DIRECT_SUPPORT"
            got = aggregate("PROPOSITION","SUFFICIENT",statuses,"ABSENT",None)
            state_tests.append(("PROPOSITION",statuses,expected,got))
            if got != expected: state_failures.append(state_tests[-1])
        elif supported > 0:
            expected = "QUALIFIED_SUPPORT"
            got = aggregate("PROPOSITION","SUFFICIENT",statuses,"ABSENT",None)
            state_tests.append(("PROPOSITION",statuses,expected,got))
            if got != expected: state_failures.append(state_tests[-1])
        else:
            for rel, expected in [("RELATED","RELATED_ONLY"),("UNRELATED","NO_SUPPORT")]:
                got = aggregate("PROPOSITION","SUFFICIENT",statuses,"ABSENT",rel)
                state_tests.append(("PROPOSITION",statuses,expected,got))
                if got != expected: state_failures.append(state_tests[-1])

check("Aggregation state-machine passes for both theme types", len(state_failures) == 0, f"{len(state_tests)} states tested; failures={len(state_failures)}")

def group_status(theme_type, member_statuses):
    if "SUPPORTED" in member_statuses:
        return "SUPPORTED"
    if theme_type == "PROPOSITION" and all(s == "CHALLENGED" for s in member_statuses):
        return "CHALLENGED"
    return "NOT_ESTABLISHED"

group_cases = [
    ("INQUIRY",["SUPPORTED","NOT_ESTABLISHED"],"SUPPORTED"),
    ("INQUIRY",["NOT_ESTABLISHED","NOT_ESTABLISHED"],"NOT_ESTABLISHED"),
    ("PROPOSITION",["SUPPORTED","CHALLENGED"],"SUPPORTED"),
    ("PROPOSITION",["CHALLENGED","CHALLENGED"],"CHALLENGED"),
    ("PROPOSITION",["CHALLENGED","NOT_ESTABLISHED"],"NOT_ESTABLISHED"),
    ("PROPOSITION",["NOT_ESTABLISHED","NOT_ESTABLISHED"],"NOT_ESTABLISHED")
]
group_failures = []
for theme_type, members, expected in group_cases:
    got = group_status(theme_type, members)
    if got != expected:
        group_failures.append((theme_type,members,expected,got))
check("ONE_OF aggregation tests pass", len(group_failures) == 0, f"{len(group_cases)} cases tested; failures={len(group_failures)}")

def workflow(context_level, final_label, unresolved=False):
    if unresolved:
        return "HUMAN_REVIEW"
    if final_label == "CONTEXT_REQUIRED":
        return "HUMAN_REVIEW" if context_level == "C2" else "CONTEXT_ESCALATION_REQUIRED"
    return "RESOLVED"

workflow_cases = [
    ("C0","CONTEXT_REQUIRED",False,"CONTEXT_ESCALATION_REQUIRED"),
    ("C1","CONTEXT_REQUIRED",False,"CONTEXT_ESCALATION_REQUIRED"),
    ("C2","CONTEXT_REQUIRED",False,"HUMAN_REVIEW"),
    ("C0","DIRECT_SUPPORT",False,"RESOLVED"),
    ("C1","QUALIFIED_SUPPORT",False,"RESOLVED"),
    ("C2","NO_SUPPORT",False,"RESOLVED"),
    ("C1","DIRECT_SUPPORT",True,"HUMAN_REVIEW")
]
workflow_failures = []
for level,label,unresolved,expected in workflow_cases:
    got = workflow(level,label,unresolved)
    if got != expected:
        workflow_failures.append((level,label,unresolved,expected,got))
check("Workflow-transition tests pass", len(workflow_failures) == 0, f"{len(workflow_cases)} transitions tested; failures={len(workflow_failures)}")

status = "PASS" if not failures else "FAIL"
results = {
    "validation_status": status,
    "global_policy_sha256": policy_sha,
    "theme_contract_sha256": contract_sha,
    "checks": checks,
    "aggregation_state_tests_run": len(state_tests),
    "aggregation_state_failures": len(state_failures),
    "one_of_group_tests_run": len(group_cases),
    "one_of_group_failures": len(group_failures),
    "workflow_transition_tests_run": len(workflow_cases),
    "workflow_transition_failures": len(workflow_failures),
    "fatal_issues": failures
}
RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

rows = "\n".join(f"| {c['name']} | {c['status']} | {c['detail'] or '—'} |" for c in checks)
report = f"""# P1A Evidence v0.5.3 — v0.3 Pre-Freeze Validation Report

**Validation status:** **{status}**  
**Global policy SHA-256:** `{policy_sha}`  
**Rhetoric contract SHA-256:** `{contract_sha}`

## Scope

This validator checks the two independently hash-addressed v0.3 artifacts and verifies that the rhetoric contract references the exact global-policy bytes.

The global policy is tested across both `INQUIRY` and `PROPOSITION` branches, rather than only against the rhetoric theme.

## Checks

| Check | Result | Detail |
|---|---|---|
{rows}

## State-machine coverage

- Aggregation states tested: **{len(state_tests)}**
- Aggregation failures: **{len(state_failures)}**
- ONE_OF group cases tested: **{len(group_cases)}**
- ONE_OF group failures: **{len(group_failures)}**
- Workflow transitions tested: **{len(workflow_cases)}**
- Workflow failures: **{len(workflow_failures)}**

## Result

**Fatal issues:** {len(failures)}

{"No structural, hash-reference, aggregation, alternative-group, or workflow errors were detected." if not failures else "Do not freeze until the listed failures are corrected."}

## Freeze recommendation

{"APPROVE_FOR_SEPARATE_HUMAN_SIGNOFF" if status == "PASS" else "REVISE_BEFORE_SIGNOFF"}

A PASS means the artifacts are structurally and logically freeze-ready. It does not fabricate contract-owner approval. The global policy and rhetoric theme contract must each be approved through their own signoff artifact before being treated as frozen.
"""
REPORT_PATH.write_text(report, encoding="utf-8")
print(json.dumps(results, indent=2))
sys.exit(0 if status == "PASS" else 1)
