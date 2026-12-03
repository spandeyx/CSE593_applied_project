# P1A Evidence v0.5.2 — Semantic-Support Gate Protocol v0.1

**Status:** FROZEN v0.1  
**Scope:** P1A theme-evidence adjudication for the Socratic corpus  
**Change rule:** Any change to labels, context rules, recurrence rules, overclaim criteria, calibration procedure, or experimental comparison requires a new protocol version. Existing outputs must not be silently rewritten.

---

## 1. Purpose

P1A Evidence v0.5.2 is designed to determine whether decomposing semantic-support adjudication into smaller, separately constrained decisions improves reliability relative to a fair single-pass baseline.

The protocol therefore does **not** assume that decomposition is superior. It treats decomposition as a methodological hypothesis to be tested.

The current 12-candidate smoke set is a **development/calibration set only** because it has already been inspected and used to revise the pipeline. It must not be used as the sole held-out evidence for a claim that decomposition improves performance.

---

## 2. Methodological hypothesis

### H1 — Decomposition hypothesis

For the same theme-passage items, using the same judge model, model revision, decoding settings, source material, context-access policy, and output label set, a staged adjudication procedure will agree more closely with blinded human reference judgments than a single-pass six-way adjudication procedure.

### H0 — Null hypothesis

The staged procedure does not improve agreement with blinded human reference judgments relative to the fair single-pass baseline.

### What may be claimed

A result may support the decomposition hypothesis only if the controlled comparison defined in Section 9 favors the decomposed condition under the pre-declared metrics.

End-to-end improvement from v0.5 to v0.5.2 may be reported separately as an engineering result, but it must **not** be attributed solely to decomposition because v0.5.2 also introduces context rules, recurrence-episode counting, blinding, and overclaim safeguards.

---

## 3. Unit of adjudication

The basic unit is a **theme–target-passage pair**.

Each unit contains only:
- `candidate_id`
- `source_id`
- `work`
- frozen `candidate_theme_label`
- frozen `candidate_definition`
- `passage_id`
- exact source passage text
- speaker metadata when already present in the source representation
- canonical neighboring source passages only when the context policy permits them

The target passage is always identifiable even when context is added.

---

## 4. Judge blinding and prohibited information

The semantic-support judge must be blind to prior model judgments.

### The judge MAY see
- frozen theme label
- frozen theme definition
- work/source identifier
- target passage identifier
- exact target passage text
- permitted local source context after a valid context escalation

### The judge MUST NOT see
- v0.4 or v0.5 evidence rankings
- prior `support_reason` fields
- prior model-generated rationales
- prior semantic labels
- prior review status
- prior recurrence strength
- prior structural-validation verdicts
- previous evidence-selection decisions
- human labels
- adjudicated gold labels
- downstream acceptance/rejection decisions
- model-generated summaries of the passage or its context

The runner must construct a sanitized input object rather than passing the original candidate JSON wholesale.

---

## 5. Frozen six-label semantic taxonomy

Exactly six first-pass labels are permitted.

### 5.1 `DIRECT_SUPPORT`
Use when the target passage, under the permitted context state, provides clear affirmative evidence for the theme substantially as formulated.

Requirements:
- relation is evidentiary, not merely topical;
- the passage supports the central claim rather than a peripheral keyword;
- no material narrowing is required for the passage to count as support.

### 5.2 `QUALIFIED_SUPPORT`
Use when the passage provides genuine support for a narrower, conditional, partial, or more cautious version of the theme, but does not justify the full formulation as written.

Typical cases:
- the passage supports one component of the theme;
- the theme uses stronger modality than the passage warrants;
- the passage supports a local claim but not the full generalization.

`QUALIFIED_SUPPORT` is evidence, but it is also a signal to the later overclaim test.

### 5.3 `CONTEXT_REQUIRED`
Use only when the semantic relation cannot be responsibly determined from the currently supplied source text because necessary local discourse information is absent.

This is a procedural semantic state, not positive evidence.

After permitted context expansion, the item must be reconsidered. If the maximum permitted context still does not resolve the relation, the item remains `CONTEXT_REQUIRED` and is routed to human review. It is not counted as supporting evidence automatically.

### 5.4 `CHALLENGES`
Use when the passage materially contradicts, undermines, limits, or supplies counterevidence against the theme as formulated.

A passage can be topically relevant and still be `CHALLENGES`.

### 5.5 `RELATED_ONLY`
Use when the passage concerns the same topic, concepts, speakers, or vocabulary but does not materially support or challenge the theme.

Topical similarity alone is insufficient for evidentiary support.

### 5.6 `NO_SUPPORT`
Use when the passage has no meaningful evidentiary relationship to the theme.

This includes coincidental lexical overlap without a substantive thematic relation.

### 5.7 Label precedence
Apply the following decision order:
1. If necessary local discourse information is missing → `CONTEXT_REQUIRED`.
2. If the passage materially opposes or undercuts the theme → `CHALLENGES`.
3. If it supports the theme substantially as written → `DIRECT_SUPPORT`.
4. If it supports only a narrower or qualified version → `QUALIFIED_SUPPORT`.
5. If it is topically relevant without evidentiary force → `RELATED_ONLY`.
6. Otherwise → `NO_SUPPORT`.

The model must not invent additional labels.

---

## 6. Local-context introduction policy

Context must not be supplied merely because more text might make a candidate look stronger.

### 6.1 Initial state: C0
Every item begins with:
- frozen theme label and definition;
- target passage only.

No neighboring passage is shown initially.

### 6.2 Permitted reasons for requesting context
`CONTEXT_REQUIRED` is permitted only when at least one of the following is present:
1. **Anaphora/deixis:** terms such as “this,” “that,” “it,” “such,” or “these” lack a recoverable referent.
2. **Elliptical reply:** the target is a short answer, concession, denial, or response whose meaning depends on a previous question.
3. **Argument dependency:** the target expresses a conclusion, objection, concession, or inference whose premises occur immediately nearby.
4. **Speaker/quotation ambiguity:** attribution is unclear without neighboring turns.
5. **Chunk-boundary truncation:** the target begins or ends inside a sentence, turn, quotation, or argumentative unit.
6. **Local discourse dependency:** the target's evidentiary direction cannot be determined without the immediately surrounding exchange.

### 6.3 C1 expansion
If C0 returns `CONTEXT_REQUIRED`, add:
- the immediately preceding canonical passage, if available;
- the immediately following canonical passage, if available.

The target passage remains explicitly marked.

### 6.4 C2 expansion
If C1 remains `CONTEXT_REQUIRED`, add at most:
- one additional preceding canonical passage;
- one additional following canonical passage.

Maximum automatic context:
- target passage plus up to two preceding and two following passages;
- maximum 1,600 model tokens in total.

If the token cap is exceeded, the nearest passages to the target take priority.

### 6.5 Prohibited context expansion
Do not automatically introduce:
- passages from another work;
- arbitrary retrieval results;
- model-generated summaries;
- prior candidate rationales;
- passages selected because they are known to support the theme;
- the entire dialogue or entire work.

### 6.6 Context does not replace the target
When context is introduced, the judgment asks:

> Does the **target passage**, interpreted within this local source context, provide the stated relation to the theme?

Surrounding passages must not be allowed to convert an unrelated target into supporting evidence merely because the surrounding text supports the theme.

### 6.7 Unresolved context cases
If C2 is still insufficient:
- retain `CONTEXT_REQUIRED`;
- set workflow status to `HUMAN_CONTEXT_REVIEW`;
- exclude the item from automatically accepted support.

`HUMAN_CONTEXT_REVIEW` is a workflow status, not a seventh semantic label.

---

## 7. Independent recurrence episodes

Passage count and recurrence count are not the same quantity.

A **recurrence episode** is a distinct argumentative occurrence of a theme within a work.

### 7.1 Same-episode rule
Two or more supporting passages belong to the same episode when they are primarily parts of one continuous argumentative exchange, including cases where they are:
- adjacent or near-adjacent turns in the same reasoning sequence;
- question and answer within the same local inquiry;
- premise, concession, inference, and conclusion of the same argument;
- immediate restatements, elaborations, examples, or consequences of one local claim.

Multiple passages from one episode count as **one** recurrence.

### 7.2 Independent-episode rule
A later supporting passage counts as an independent recurrence only when it constitutes a distinct argumentative occurrence that can stand as separate evidence for the theme rather than merely continuing the earlier episode.

At least one substantive independence signal should be present:
- a clear local topic or subquestion transition;
- a new argumentative sequence;
- a renewed examination of the same theme in a materially different context;
- a separate example or application that does not depend on the earlier episode for its evidentiary force.

Passage distance alone never proves independence.

### 7.3 Provisional clustering heuristic
For automated pre-clustering only:
- supporting passages with passage-index distance ≤ 2 are provisionally placed in the same episode.

This heuristic may merge too much or too little. Human semantic review may merge farther-apart passages when they are still one continuous argument.

Human review must **not** split a continuous episode merely to increase recurrence counts.

### 7.4 Recurrence scale
After semantic review:
- `R0`: 0 accepted supporting episodes
- `R1_LOCAL`: 1 accepted supporting episode
- `R2_RECURRING`: 2 independent supporting episodes
- `R3_STRONGLY_RECURRING`: 3 or more independent supporting episodes

A theme may be described as **recurring within the work** only at `R2_RECURRING` or above.

Legacy v0.4 recurrence fields must not be silently overwritten; v0.5.2 recurrence is stored separately.

---

## 8. Theme overclaim test

The overclaim test is performed only after passage-level semantic support has been adjudicated.

### 8.1 Inputs
The overclaim judge may see:
- frozen theme label;
- frozen theme definition;
- accepted `DIRECT_SUPPORT` and `QUALIFIED_SUPPORT` source passages;
- accepted `CHALLENGES` passages;
- recurrence-episode count;
- work/source metadata.

It must not see prior model rationales or prior overclaim judgments.

### 8.2 Core question
> Would a cautious reader, given only the accepted source evidence, be justified in asserting the frozen theme exactly as written?

### 8.3 Overclaim dimensions
Evaluate six dimensions:
1. **Attribution** — Does the theme wrongly attribute an interlocutor's statement, a dramatic exchange, or an unresolved question to Socrates or Plato as a settled view?
2. **Scope** — Does the theme generalize beyond the contexts actually supported?
3. **Modality/strength** — Does the theme use stronger language than the source warrants, such as “always,” “inherently,” “proves,” or “independent,” when the text only raises, questions, suggests, or qualifies?
4. **Resolution status** — Does the theme present an open, dialectical, or aporetic inquiry as a settled doctrine?
5. **Recurrence** — Does the theme imply recurrence when fewer than two independent supporting episodes exist?
6. **Interpretive import** — Does the theme introduce modern or external conceptual commitments not justified by the source evidence?

### 8.4 Overclaim outcomes
Exactly three outcomes are allowed:
- `PASS`
- `NARROWING_REQUIRED`
- `REJECT_THEME`

### 8.5 Revision rule
The overclaim stage must not silently rewrite the frozen v0.4 theme.

If narrowing is required:
- preserve the original candidate;
- create a new revised candidate version or child ID;
- record the reason for revision;
- rerun evidence adjudication against the revised wording before acceptance.

---

## 9. Controlled decomposition experiment

### 9.1 Why a controlled baseline is required
Historical v0.5 output is useful as an engineering baseline, but it is not sufficient for a causal claim about decomposition because v0.5.2 changes several things at once.

Therefore the decomposition hypothesis is tested with two controlled conditions.

### 9.2 Condition M — Monolithic control
For each theme-passage item, the same judge model receives the permitted input and is asked in one semantic decision to choose one of the six frozen labels.

If it chooses `CONTEXT_REQUIRED`, the same deterministic context-expansion policy is applied and the monolithic judgment is repeated.

The prompt must not expose prior model outputs or human labels.

### 9.3 Condition D — Decomposed gate
For the same item and same source information:

**D1 — Context sufficiency**
- Decide only whether the current source packet is sufficient for semantic adjudication.
- Output: `SUFFICIENT` or `CONTEXT_REQUIRED`.
- No support label is produced at this stage.

**D2 — Semantic relation**
- Once context is sufficient, decide only among:
  - `DIRECT_SUPPORT`
  - `QUALIFIED_SUPPORT`
  - `CHALLENGES`
  - `RELATED_ONLY`
  - `NO_SUPPORT`

If C2 remains insufficient, the final six-label output is `CONTEXT_REQUIRED`.

### 9.4 Controlled variables
For M and D, keep fixed:
- judge model family;
- exact model revision;
- decoding policy;
- sampling policy;
- source texts;
- theme definitions;
- context-access rules;
- context cap;
- held-out items;
- output schema;
- preprocessing;
- model checkpoint.

The decomposition architecture is the intended manipulated variable.

### 9.5 No chain-of-thought requirement
Neither condition should request hidden reasoning or long free-form explanations.

Machine outputs should be compact structured records. Short, auditable support notes may be stored if needed, but they are not used as ground truth.

---

## 10. Human calibration and reference procedure

### 10.1 Development/calibration phase
The existing 12-candidate smoke set may be used to:
- test rubric clarity;
- identify ambiguous label boundaries;
- test context-expansion behavior;
- debug parsers and validators;
- refine prompts before the confirmatory evaluation is frozen.

Because these examples have already influenced pipeline design, they are **not held-out test evidence**.

### 10.2 Human review fields
For each calibration/evaluation item, humans record:
- six-way semantic label;
- whether additional local context was required;
- episode identifier for accepted evidence;
- overclaim outcome at theme level;
- concise review note where necessary.

### 10.3 Blinding
Human reviewers must not see:
- whether the item came from Condition M or D;
- model labels;
- model rationales;
- prior rankings;
- prior recurrence labels;
- downstream acceptance status.

Item order should be randomized for evaluation.

### 10.4 Reviewer calibration
Before held-out evaluation:
1. Review a small anchor set that is not part of the held-out test.
2. Discuss label-boundary disagreements.
3. Freeze the rubric.
4. If definitions are changed, increment the protocol version before any confirmatory test.

### 10.5 Independent annotation
For a confirmatory human-reference evaluation, two independent human reviewers should label the held-out items before adjudication.

If only one reviewer is available, the evaluation remains a **single-reviewer pilot** and must not be described as a multi-annotator human gold standard.

### 10.6 Agreement reporting
Before adjudicating disagreements, report:
- raw percent agreement;
- Cohen's kappa for the six-way label when two reviewers are used;
- per-label disagreement counts.

If more than two reviewers are later used, Krippendorff's alpha may be added.

### 10.7 Adjudication
After independent annotation:
- reviewers inspect disagreements;
- produce a final adjudicated reference label;
- preserve the original independent labels in the audit record.

Never overwrite pre-adjudication annotations.

---

## 11. Held-out evaluation freeze

Before either Condition M or Condition D is executed on the confirmatory set, create and freeze:

`p1a_v0_5_2_heldout_manifest_v0_1.json`

The manifest must record:
- item IDs;
- source works;
- sampling method;
- exact item count;
- model revision;
- prompt/protocol version;
- context policy version;
- decoding settings;
- random seed where applicable.

The held-out set must contain items not used to tune the v0.5.2 prompts.

No prompt, label definition, context rule, or threshold may be changed after held-out model results are inspected without declaring a new experiment/version.

---

## 12. Evaluation metrics

### Primary metric
- macro-F1 against the adjudicated human six-way labels

Macro-F1 is primary because the semantic labels are expected to be imbalanced.

### Secondary metrics
- overall accuracy;
- per-label precision, recall, and F1;
- `DIRECT_SUPPORT` precision;
- combined support precision for `DIRECT_SUPPORT + QUALIFIED_SUPPORT`;
- false-support rate: human `CHALLENGES`, `RELATED_ONLY`, or `NO_SUPPORT` predicted as positive support;
- context-request precision and recall;
- unresolved `CONTEXT_REQUIRED` rate;
- overclaim outcome accuracy/macro-F1;
- recurrence-episode agreement.

### Statistical comparison
Because M and D judge the same held-out items, compare them as paired conditions.

Report:
- observed difference in macro-F1;
- a paired/stratified bootstrap 95% confidence interval for the difference;
- error counts by semantic category.

### Decision rule
The methodological claim “decomposition improved semantic-support adjudication” is supported only if:
1. the decomposed condition has higher macro-F1 than the monolithic condition; and
2. the 95% confidence interval for the improvement excludes zero in favor of decomposition; and
3. the false-support rate does not worsen.

If the point estimate improves but the interval includes zero, report the result as **inconclusive**, not as proof of benefit.

If decomposition improves one safety-relevant metric but worsens another, report the tradeoff rather than claiming general superiority.

---

## 13. Failure and recovery rules

The decomposed pipeline must not allow an early model error to become irreversible solely because a later stage cannot inspect the source.

Therefore:
- every semantic stage retains access to exact immutable source text;
- model-generated summaries are never substituted for source passages;
- source IDs remain traceable throughout;
- context escalation can recover missing local discourse information;
- `CHALLENGES` evidence is preserved rather than filtered away;
- unresolved cases may abstain and route to human review;
- downstream stages may not transform a negative/ambiguous passage into positive evidence without a new semantic adjudication.

---

## 14. Audit requirements

For every model judgment, record:
- protocol version;
- condition (`M` or `D`);
- model name and revision;
- source/work ID;
- theme candidate ID;
- target passage ID;
- context level (`C0`, `C1`, `C2`);
- exact passage IDs shown;
- output label;
- parse validity;
- timestamp;
- prompt version;
- whether the item later entered human adjudication.

Raw model outputs must be retained separately from normalized parsed outputs.

---

## 15. Progression rule

P1A Evidence v0.5.2 proceeds in this order:
1. Freeze this protocol.
2. Build the semantic-support gate runner.
3. Build deterministic validator/audit logging.
4. Run only on the existing development/calibration set.
5. Human-review calibration outputs.
6. Revise only through explicit protocol/prompt versioning if required.
7. Freeze a new held-out evaluation manifest.
8. Run controlled M vs D comparison.
9. Evaluate against blinded human reference labels.
10. Decide whether decomposition is empirically supported.
11. Only then scale the chosen design to broader P1A evidence processing.

---

## 16. Interpretation boundary

This protocol tests a narrow claim:

> Whether staged semantic-support adjudication improves evidence-label reliability relative to a fair single-pass adjudicator under controlled conditions.

It does **not** by itself establish that:
- decomposition always improves LLM performance;
- the extracted themes are philosophically correct;
- the corpus is exhaustive;
- an LLM judge is equivalent to expert philosophical interpretation;
- recurrence implies doctrinal importance;
- an accepted theme represents the historical Socrates.

Those questions require separate evidence and evaluation.

---

## 17. Research rationale

The protocol is intentionally comparative because prior work does not justify assuming decomposition is universally superior. Research on least-to-most and modular prompting shows that decomposition can improve some complex tasks, while later evaluation research has reported mixed results and has shown that fair non-decomposed baselines can match decomposed evaluators in some settings. LLM judges also exhibit evaluation biases, which motivates blinding, human reference judgments, and preservation of exact source evidence.

Relevant methodological references:
- Zhou et al. (2022), *Least-to-Most Prompting Enables Complex Reasoning in Large Language Models*.
- Khot et al. (2023), *Decomposed Prompting: A Modular Approach for Solving Complex Tasks*.
- Li et al. (2025), *DnA-Eval: Enhancing Large Language Model Evaluation through Decomposition and Aggregation*.
- Chen et al. (2024), *Humans or LLMs as the Judge? A Study on Judgement Bias*.
- Steindl et al. (2026), *Does Task Decomposition Improve Automatic NLG Evaluation?*.
