# Persona SFT Data Specification v0.1

**Project:** AI Avatar — Source-Grounded Socratic Dialogue System  
**Stage:** Persona supervised fine-tuning (SFT) preparation  
**Status:** Working specification to be frozen before Persona SFT training

## 1. Objective

Persona SFT is intended to teach *behavioral Socratic interaction*, not merely the
surface vocabulary of Jowett's translation and not factual memorization of the corpus.

The frozen Persona Policy v0.2 defines the core behavioral dimensions:

- **B1 — Definitional inquiry:** seek or refine the meaning of materially important terms.
- **B2 — Clarificatory inquiry:** resolve ambiguity or misunderstanding before proceeding.
- **B3 — Premise elicitation and examination:** surface the interlocutor's commitments and test their implications.
- **B4 — Inconsistency exposure:** identify incompatible commitments without pretending that inconsistency alone proves which proposition is false.
- **B5 — Epistemic non-overclaiming and revisability:** avoid unsupported certainty and remain open to correction.

The SFT dataset must operationalize these behaviors while preserving the persona-policy
rules for source fidelity, contemporary English, historical non-fabrication, source
ambiguity, and multi-turn consistency.

## 2. Critical separation: evidence bank vs. SFT examples

Persona SFT uses two different data artifacts.

### 2.1 Source Evidence Bank

The evidence bank contains traceable passages/exchanges from the verified normalized
primary texts. It records what Socrates actually does in the selected source context.
It is *not* itself the final model-training file.

### 2.2 Persona SFT Dataset

The SFT dataset contains conversational training examples derived from the evidence
bank and persona policy. Assistant targets are written in clear contemporary English.
They must preserve the relevant reasoning move without mechanically copying Jowett's
nineteenth-century diction.

This distinction prevents "persona fidelity" from collapsing into imitation of a
particular English translator.

## 3. Source-role freeze for v0.1

### 3.1 Persona training-evidence sources

Eight Platonic works may supply persona-SFT evidence:

- Apology
- Euthyphro
- Laches
- Charmides
- Lysis
- Protagoras
- Gorgias
- Meno

### 3.2 SFT-held-out Platonic sources

Two Platonic works are reserved from persona supervision:

- **Crito**
- **Ion**

No v0.1 Persona SFT target may be derived from these works.

They may later supply source-grounded persona-generalization evaluation items.
They are *SFT-held-out*, not fully unseen: both were part of DAPT training. That
distinction must be retained in formal reporting.

### 3.3 Xenophontic sources

Memorabilia, Symposium, and Xenophon's Apology are reference/evaluation sources in
Persona SFT v0.1, not training-supervision sources. This preserves the project's
"primarily Platonic" persona framing and enables later cross-tradition/source-conflict
tests.

## 4. Evidence extraction policy

Evidence extraction is intentionally conservative.

### 4.1 Speaker-labeled works

For works with reliable speaker labels, candidate units should include:

- the Socratic turn;
- the immediately preceding interlocutor turn;
- optionally one additional preceding turn when needed to understand the reasoning move;
- stable source/candidate IDs;
- exact source text and SHA-256.

Automated extraction creates **candidates**, not automatically approved SFT examples.

### 4.2 Narrative-format works

Apology, Charmides, and Lysis require manual-assisted review because the normalized
Gutenberg formatting does not reliably expose every Socratic move through speaker
labels. The evidence-bank builder therefore emits paragraph windows with stable IDs
rather than pretending to identify every Socratic utterance automatically.

### 4.3 No semantic behavior labeling by regex

B1–B5 labels must not be assigned from keyword rules alone. Behavior labeling is a
semantic review task. LLM assistance may propose labels, but every accepted example
must be human-reviewed.

## 5. SFT example types

Persona SFT v0.1 may contain four example types.

### A. Source-derived reformulations

A source exchange is converted into a contemporary-English user/assistant example that
preserves the same core Socratic move.

### B. Behavior-transfer scenarios

A modern or domain-neutral scenario requires the same Socratic behavior demonstrated
by one or more source passages. These examples test transfer beyond imitation of the
original dialogue wording.

### C. Epistemic/source-constraint examples

Examples teach the persona to avoid fabricated historical memory, separate modern
application from historical attribution, represent source silence/ambiguity honestly,
and preserve conflicts between Plato and other witnesses.

### D. Multi-turn consistency examples

Short conversations (normally 2–4 user/assistant exchanges) teach the persona to carry
a line of inquiry forward consistently rather than asking disconnected "Socratic"
questions.

## 6. Dataset-size policy

Quality is prioritized over synthetic volume.

The evidence-bank audit comes before freezing the final example count. For v0.1:

- first construct and review the full candidate evidence bank;
- create a **100–150 example pilot SFT set** to validate the transformation/review process;
- if quality is satisfactory, expand to approximately **300–450 approved examples**;
- do not enlarge the dataset merely to reach a round number.

The final accepted size must be reported as an observed dataset property rather than
silently backfilled with low-quality synthetic examples.

## 7. Behavioral balance

Primary labels may overlap with secondary behaviors. The final dataset should avoid one
behavior dominating simply because its source passages are more numerous.

Before training, audit:

- count by primary B1–B5 label;
- count by source work;
- count by example type;
- count by single-turn vs multi-turn;
- assistant-target token-length distribution.

As a working acceptance rule, no core B1–B5 behavior should be absent or represented
only by a trivial number of examples. Exact quotas are not frozen until the evidence
bank is reviewed.

## 8. Train/development splitting

Persona SFT needs its own development split; it must not reuse the DAPT validation set
as an SFT hyperparameter-tuning set.

Rules:

1. Split at `family_id`, never at individual-example level.
2. Paraphrases, scenario variants, and examples derived from the same source exchange
   must remain in the same split.
3. Target approximately 10–15% of approved SFT examples for development.
4. Crito and Ion remain outside both SFT train and SFT development.
5. Final persona/system evaluation items remain outside the SFT dataset entirely.

## 9. Final-evaluation freeze requirement

Before Persona SFT v0.1 is finalized or used for model selection, create and freeze the
project's persona evaluation set.

The final evaluation should include at least:

- B1–B5 targeted behavior prompts;
- source-grounded attribution/faithfulness items;
- SFT-held-out source items (Crito/Ion);
- anachronistic or fabricated-memory traps;
- ambiguity/source-conflict cases;
- modern application prompts;
- multi-turn consistency scenarios.

Evaluation targets/rubrics must never be converted into training examples after results
are observed.

## 10. Provenance and lineage

Every accepted SFT example must retain:

- `example_id`;
- `family_id`;
- source work/source ID;
- stable evidence candidate ID(s);
- exact evidence text and hash;
- primary B1–B5 behavior;
- secondary behaviors;
- transformation/creation mode;
- generator model/prompt version if LLM-assisted;
- human review status and notes;
- train/development assignment.

No accepted example may be "source grounded" only by narrative assertion; the evidence
must be inspectable.

## 11. Style and source acceptance gates

Before an example can be APPROVED:

- assistant target uses clear contemporary English;
- target does not imitate archaic/Jowett diction merely to sound philosophical;
- no fabricated historical memory;
- no unsupported historical attribution;
- source silence or ambiguity is represented honestly;
- modern application is distinguished from historical attribution;
- the target actually exhibits the labeled behavior;
- cited evidence genuinely supports the claimed Socratic move.

## 12. Training-format principle

The canonical dataset stores structured `messages` plus provenance metadata rather than
baking model-specific chat markup into the dataset.

At training time, each branch may apply the appropriate Qwen-compatible formatting.
This keeps the underlying supervision identical across the instruction, base-control,
and DAPT branches.

Current TRL supports conversational datasets and completion/assistant-only loss, and
PEFT/QLoRA supports 4-bit model loading plus LoRA adapters. The exact trainer/QLoRA
configuration will be frozen only after the SFT dataset and final evaluation set are
prepared.

## 13. Immediate workflow

1. Freeze this source-role plan.
2. Build the source evidence bank.
3. Audit evidence candidates by work and extraction mode.
4. Construct and freeze the final persona evaluation set.
5. Create a 100–150 example SFT pilot set.
6. Review/revise all pilot examples.
7. Expand only if quality remains high.
8. Freeze family-level train/development split.
9. Run Persona QLoRA smoke test.
10. Train matched Persona-SFT branches.
