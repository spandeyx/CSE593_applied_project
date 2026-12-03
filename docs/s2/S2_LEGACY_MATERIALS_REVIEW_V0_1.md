# VideoAvatar — S2 legacy persona-SFT review v0.1

**Review boundary:** Original user-supplied `s2_legacy_materials_review.tar.gz`; all four legacy types opened and inspected. This report is a source-code/design review, not proof that the old builder works on the current normalized SOL corpus. No models were loaded; no training was performed.

## Exact files in archive

| Path | SHA-256 | Conclusion |
|---|---|---|
| `docs/archive/persona_sft_v0.1/persona_sft_data_spec_v0.1.md` | `ae03559654c4c78bf44741f9811c815df5272d4e34fa664c8ee683c6122068d6` | Retain as historical working specification; not frozen |
| `docs/archive/persona_sft_v0.1/persona_sft_example_schema_v0.1.json` | `fcbe62bf7ed4cb669738d6d95a66c3c15ca8f160b1b3856fc821036118b53781` | Extend with next version only after contract review |
| `docs/archive/persona_sft_v0.1/persona_sft_source_plan_v0.1.csv` | `7f1749b2f9385f1a99a76310741d4aef22d536971c22f124da8ca07147f79f07` | Keep source roles; verify intended freeze |
| `docs/archive/persona_sft_v0.1/build_persona_evidence_bank.py` | `a6cc158d9be8e5ef6903b32120ac617fa8eabc448b1ebc86bd3ea67862693c10` | Source evidence candidate extractor only; inspect before production |
| `src/data/build_persona_evidence_bank.py` | `a6cc158d9be8e5ef6903b32120ac617fa8eabc448b1ebc86bd3ea67862693c10` | Byte-identical to archived copy |

Mac-specific `._*` resource-fork metadata files in the tar were excluded from substantive review. The old `docs/data/persona_sft_data_spec_v0.1.md` mentioned in an earlier screenshot was **not present** in this archive; its contents were not compared.

## Source plan and experimental roles

The CSV has 13 distinct sources: **8** persona-training evidence works (*Apology, Euthyphro, Laches, Charmides, Lysis, Protagoras, Gorgias, Meno*); **2** SFT-held-out works (*Crito, Ion*); **3** cross-tradition reference-only works (*Memorabilia, Symposium, Xenophon's Apology*). The eight training works use five speaker-label and three narrative-manual extraction modes. Held-out items and Xenophon should not become persona-SFT supervision.

The specification expressly notes that SFT-held-out is **not** DAPT-unseen. *Crito* also served in S1 iterative development, so those observed prompts are not fresh held-out testing. Separate final evaluation prompts and rubrics should be locked before SFT model selection.

## Strong decisions worth retaining

- Behavioral persona targets **B1–B5** from frozen persona policy v0.2, not archaic surface style.
- The source evidence bank is **not** the SFT messages dataset; candidate extraction does not grant philosophical approval.
- Contemporary-English source-derived, behavior-transfer, epistemic/source-constraint, and multi-turn example types.
- Pilot target **100–150 reviewed examples**, possible expansion to **300–450** only after evidence review; these are goals, not observed records.
- Train/development split by **family_id**, approx. 10–15% development, never by individual paraphrase.
- Final persona evaluation set should be frozen before SFT dataset is finalized, with no leakage of evaluation answers into supervision.
- No label B1–B5 assigned solely from keyword regex or without substantive review.

## Significant gaps / hazards to address before candidate-builder use

1. **Evidence anchor fidelity:** Builder `clean()` strips trailing whitespace, collapses blank lines, and concatenates preceding turns. `evidence_sha256` is over the reconstructed string, not a validated exact canonical source span. It saves full normalized-file SHA in the per-source summary but **not** in each candidate, and provides no source character offsets or source span fingerprints. Do not advertise generated `evidence_text` as verbatim audit-aligned source evidence without separately verifiable anchors.
2. **Speaker parsing is unproven:** `SPEAKER_RE` matches uppercase `NAME:` blocks but is purely structural. No source-level assertion verifies that normalized works conform to this format, that it preserves all speaker turns, or that a matched label corresponds to a truthful speaker attribution. The builder selects `SOCRATES` or `SOCR.` syntactically. Audit samples against real texts before admission.
3. **Narrative context/family leakage:** Overlapping sliding paragraph windows do not certify Socratic speech or stable argument boundaries. Overlapping/near-duplicate windows must belong to the same leakage-control group where appropriate; the builder emits no `family_id` for candidates.
4. **Builder output overwrite:** `open('w')` and `write_text(...)` overwrite its three default output files on repetition. Preserve prior results and run only in a new, designated output version with a nonoverwrite policy.
5. **Schema lifecycle mismatch:** `split` must already be `train` or `development` on every record, while unapproved examples should be `UNASSIGNED` until reviewed and grouped. Source evidence is structurally required, but claim-to-source entailment cannot be established by the JSON schema.
6. **Insufficient training-data gate:** JSON schema permits a `messages` array of two `system` messages without any assistant target, optional `example_type`, and allows `review.status=REJECTED` with `provenance.human_reviewed=true`. Separate deterministic validation must require approved status, permitted message order, nonempty assistant targets, verified provenance and non-leakage before training.
7. **Provenance/review depth:** Reviewer identity/date, source speaker/turn-span confidence, versioned transformation protocol and agreement on ambiguous semantic cases are not required. These should be part of a versioned admission process rather than silently inserted into the legacy files.

## S2 experimental principle

S2 is Qwen instruction-model lineage + persona SFT, **without RAG**. S3 uses the same trained persona adapter with the fixed S1 retriever. Do not feed cached [E#] evidence as if it is newly retrieved in S2, nor train on S1 failure analyses or any frozen evaluation answers. Compare S0 with S2 and S1 with S3 under matched inference conditions. Do not silently merge rule-based quality-retry variants into a single experimental baseline.

## Decision

**RETAIN** legacy specification, source plan, and builder as versioned historical inputs. **DO NOT RUN** old builder as a source-verified training dataset producer yet. Execute the included **read-only structural source preflight** on SOL; inspect the resulting counts and first-source samples; prepare a minimally revised candidate extractor retaining original normalized spans and a separate schema+admission validator. Freeze the final persona evaluation set before training.

The report does not authorize SFT training, source-role freeze or revision of S0/S1 pins.
