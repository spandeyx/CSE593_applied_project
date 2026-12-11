# P1A v0.5.2 held-out evaluation v1.0

Runs the confirmatory step that the frozen P1A v0.5.2 protocol specifies but that was never carried out:
- a frozen held-out set (§11);
- two independent human annotators with an anchor set and adjudication (§10);
- the protocol's decision rule for the single (M) and two-step (D) prompts (§12).

It also tests one new pre-registered hypothesis from the re-score of the pilot (`experiments/p1a_rescore/v1_0/`): the single prompt is a high-precision support filter. Everything is in `PLAN_v1_0.md`, frozen before any held-out label or model output existed.

## Files

| File | What |
|---|---|
| `PLAN_v1_0.md` | Pre-registered plan: items, annotation, judges, analyses, decision rules |
| `LABELLING_GUIDE_v1_0.md` | Frozen guide shown to the annotators |
| `build_heldout.py` | Builds the 144 items, the hidden stratum key, the §11 manifest, the blind HTML sheets and the Google Forms script (seed 20261208, deterministic) |
| `score_heldout.py` | `agreement` (human agreement and adjudication sheet) and `score` (decision rule, H2, secondary) |
| `tests/test_heldout.py` | Determinism, design and blindness checks; scoring on synthetic data |
| `SHA256SUMS.txt` | Checksums of the files above |

The built outputs are in `results/p1a_heldout_v1_0/`, with checksums in `SHA256SUMS_outputs.txt`:
- `for_annotators/`: blind sheets (offline fallback);
- `for_google_forms/create_forms.gs`;
- `not_for_annotators/`: runner manifest, stratum key and §11 manifest. **Annotators must not see this folder** until adjudication is finished.

## Steps

**1. Create the forms.** In your own Google account:
1. Open https://script.google.com and choose **New project**.
2. Delete the sample code, paste all of `results/p1a_heldout_v1_0/for_google_forms/create_forms.gs`, and press **Save**.
3. Choose `create_anchor` in the function menu next to **Run**, and press **Run**. Google asks you to allow the script to manage your forms; allow it.
4. Repeat for `create_A`, then `create_B`. Each takes 1–3 minutes.
5. Open **Execution log**. It prints a SHARE LINK and an EDIT LINK for each form.

**2. Make each form open to anyone with the link.** In each form (EDIT LINK):
1. Under **Settings → Responses**, turn off any "Restrict to users in …" option. ASU accounts often turn it on by default; the script tries to turn it off.
2. Press **Publish** if the form shows it, and set responders to **Anyone with the link**.
3. If your ASU account does not allow this, run the script from a personal Google account instead, or use the offline HTML sheets in `for_annotators/`.

**3. Practice (protocol §10.4).**
1. Send the practice-form link to both annotators.
2. Each labels the 8 items alone.
3. They then compare answers and talk through any differences. The guide does not change after this.

**4. Labelling.**
1. Send the annotator A link to one person and the annotator B link to the other. Never send both links to the same person.
2. Each labels all 144 items alone, with no AI tools and no discussion.
3. Signed-in Google users keep a saved draft; otherwise the form must be finished in one sitting.

**5. Export and freeze.**
1. When both have submitted, open each form's **Responses** tab, choose **Download responses (.csv)**, and save the files as `results/p1a_heldout_v1_0/labels/annotator_A.csv` and `annotator_B.csv`.
2. Then run:

```bash
python3 experiments/p1a_heldout/v1_0/p1a_heldout_v1_0/score_heldout.py agreement --a results/p1a_heldout_v1_0/labels/annotator_A.csv --b results/p1a_heldout_v1_0/labels/annotator_B.csv --key results/p1a_heldout_v1_0/not_for_annotators/stratum_key_v1_0.csv --out results/p1a_heldout_v1_0/agreement
```

This records the human agreement, with the input hashes, and writes an adjudication sheet listing every item.

**6. Adjudicate.**
1. The two annotators fill `final_label` for each disagreement together.
2. Items they agreed on are pre-filled.
3. Save the sheet as `results/p1a_heldout_v1_0/labels/gold_adjudicated.csv`.

**7. Run the judges (only now).**
1. Copy `not_for_annotators/heldout_items_v1_0.jsonl` to Sol.
2. Run the frozen runner with `--items-manifest <that file> --run-tag heldout_v1 --condition BOTH`.
3. Copy the summary CSV back.
4. The FactCG threshold is fixed on the 41 development items before this run.

**8. Score.**

```bash
python3 experiments/p1a_heldout/v1_0/p1a_heldout_v1_0/score_heldout.py score --gold results/p1a_heldout_v1_0/labels/gold_adjudicated.csv --key results/p1a_heldout_v1_0/not_for_annotators/stratum_key_v1_0.csv --summary <held-out runner summary CSV> --agreement <agreement JSON from step 5> --factcg results/p1a_heldout_v1_0/factcg/apply/factcg_heldout_decisions_v1_0.csv --out results/p1a_heldout_v1_0/scores
```

## FactCG judge (plan section 6, secondary)

Files, with checksums in `SHA256SUMS_factcg.txt` (written 2026-12-10, after the gold labels were frozen and before any model was run on the held-out items):

| File | What |
|---|---|
| `factcg_heldout.py` | `prepare` (laptop), `calibrate` and `apply` (Sol) |
| `tests/test_factcg.py` | Threshold rule, template, inputs, and the calibrate → apply checks, with a stand-in scorer |
| `jobs/factcg_job.sbatch` | Sol job; `MODE=calibrate` or `MODE=apply` |
| `jobs/heldout_judges_job.sbatch` | Sol job for step 7: the frozen v0.5.2 runner (M and D) on the 144 held-out items; it checks the runner and protocol checksums first |

How it follows the plan and the authors:
- Model `yaxili96/FactCG-DeBERTa-v3-Large`, pinned to Hugging Face commit `0430e350…`. Inference copies the authors' code (github.com/derenlei/FactCG at commit `41f18541`): their instruction template, nltk sentence chunks of up to 550 word tokens with the maximum over chunks, `max_length` 2048, softmax, class index 1 = supported. Every passage here fits in one chunk.
- Premise: the passage. Claim: the theme label and frozen definition, the same text used for BM25 (`build_heldout.theme_text`).
- Threshold: the authors' "tune" rule on the 33 development items whose label is not CONTEXT_REQUIRED (26 supported, 7 not). Thresholds 0.01–0.99, supported if p > t, and the first threshold with the highest balanced accuracy wins.
- `apply` refuses to run if the script changed since `calibrate`, or if the development probabilities move by more than 0.001. It writes `key,supported,p,chunks` for `score_heldout.py score --factcg`.

Inputs are built with `python3 experiments/p1a_heldout/v1_0/p1a_heldout_v1_0/factcg_heldout.py prepare --repo . --out results/p1a_heldout_v1_0/factcg/inputs`. The held-out file holds text only, with no label and no stratum. Its checksums are in `results/p1a_heldout_v1_0/factcg/inputs/SHA256SUMS_inputs.txt`.

Limit to report: most themes are defined as inquiries ("A philosophical inquiry into whether …"). FactCG checks whether a passage entails the claim, so it fits question-themes less well than statement-themes. The plan fixed this design before any result.

### Running it on Sol

1. From the laptop, copy the package and the inputs (your password and Duo are needed):

```bash
ssh ASURITE@sol.asu.edu "mkdir -p /scratch/ASURITE/VideoAvatar/experiments /scratch/ASURITE/VideoAvatar/results/p1a_heldout_v1_0"
```

```bash
scp -r experiments/p1a_heldout ASURITE@sol.asu.edu:/scratch/ASURITE/VideoAvatar/experiments/
```

```bash
scp -r results/p1a_heldout_v1_0/factcg ASURITE@sol.asu.edu:/scratch/ASURITE/VideoAvatar/results/p1a_heldout_v1_0/
```

2. On the Sol login node, once, download the model (about 1.74 GB; the authors' 5 GB Lightning checkpoint is not needed) and the nltk sentence data. Install nltk first if the environment lacks it:

```bash
PY=/home/$USER/.conda/envs/avatar-dapt-v01/bin/python; $PY -c "import nltk" || $PY -m pip install nltk
```

```bash
/home/$USER/.conda/envs/avatar-dapt-v01/bin/python -m nltk.downloader -d /scratch/$USER/nltk_data punkt punkt_tab
```

```bash
HF_HOME=/scratch/$USER/hf_cache /home/$USER/.conda/envs/avatar-dapt-v01/bin/python -c "from huggingface_hub import snapshot_download; print(snapshot_download('yaxili96/FactCG-DeBERTa-v3-Large', revision='0430e3509dbd28d2dff7a117c0eae25359ff3e80', allow_patterns=['*.json', '*.safetensors', 'spm.model']))"
```

3. Fix the threshold:

```bash
cd /scratch/$USER/VideoAvatar/experiments/p1a_heldout/v1_0/p1a_heldout_v1_0 && sbatch --export=ALL,MODE=calibrate jobs/factcg_job.sbatch
```

4. Copy `results/p1a_heldout_v1_0/factcg/calibrate/` back to the laptop and record its checksum. The threshold is then frozen.

5. Score the held-out items:

```bash
cd /scratch/$USER/VideoAvatar/experiments/p1a_heldout/v1_0/p1a_heldout_v1_0 && sbatch --export=ALL,MODE=apply jobs/factcg_job.sbatch
```

6. Copy `results/p1a_heldout_v1_0/factcg/apply/` back and pass the decisions file to step 8.

## Status

- 2026-12-07: built and frozen.
- 2026-12-10: both annotators' labels collected and frozen (`results/p1a_heldout_v1_0/labels/`, provenance in `PROVENANCE_v1_0.md`); agreement step run; adjudicated gold frozen.
- 2026-12-10: FactCG script added (section above). No model has been run on the held-out items.
- 2026-12-10: FactCG threshold fixed on the development items (0.23) and frozen.
- 2026-12-10: **Amendment v1.1** (`AMENDMENT_v1_1.md`). The frozen runner refuses the 24 other-work items, so judges M and D run on the 120 same-work items; the primary analyses use those 120 items. Written at 19:23:45 MST, before any held-out output of M or D existed (judges job started 19:28:14).
- 2026-12-10: M, D and FactCG run on Sol; all pre-registered analyses run. Results: `results/p1a_heldout_v1_0/RESULTS_v1_1.md`.
