# S0–S4 comparison v1.2

Answers from all six arms to the same questions, blinded for scoring, then frozen scores, then unblinded results. It answers the project's research question: does each ingredient (retrieval, persona fine-tuning, domain-adaptive pre-training) improve the Socratic dialogue partner? The key contrast is **S4 − S4-control**: DAPT is the only difference.

This package generates and scores; it trains, tunes and selects nothing. Two question sets:

| Set | File | Size | Scoring |
|---|---|---|---|
| `dev` | S2 `frozen/development_prompts.jsonl` (SHA-256 `5bd77c05…`) | 25 items, 58 user turns | S2's development keys and rubric (4 dimensions) |
| `private` | Private final benchmark `inference_prompts_v1.jsonl` (SHA-256 `74772a85…`, publicly committed on 2026-11-28) | 40 items, 50 user turns | The benchmark's frozen protocol and keys (10 dimensions) |

The private questions, keys and answers are not in this repository. The code checks the private file only by hash and counts and never prints from it. **Each arm answered the private set once.**

## Arms

| Arm | Weights | Pipeline | Code that runs it |
|---|---|---|---|
| S0 | Qwen3-4B-Instruct-2507 | Matched prompt, no retrieval | S2 development-run procedure |
| S1 | Instruct | Grounded: grounded prompt and policy v1.1, excerpts for source questions, up to 2 attempts | Frozen integration `Context` and `HFBackend`; turns by policy v1.1 `handle` |
| S2 | Instruct + S2 epoch-02 adapter | Matched | S2 development-run procedure |
| S3 | Instruct + ability-recovery adapter | Grounded (policy v1.1) | As S1, with the frozen adapter checks |
| S4 | DAPT pilot (from Qwen3-4B-Base) + S4 v1.1 epoch-02 adapter (LoRA + 2 chat-token rows) | Matched | S2 procedure; S4 weights, S2's chat template, stop tokens 151645/151643 |
| S4-control | Qwen3-4B-Base + S4-control v1.1 epoch-02 adapter | Matched | As S4 |

All arms: BF16, greedy, at most 384 new tokens and 4,096 input tokens, each item a separate conversation with the arm's own earlier answers as history. Epoch 2 is used for S2, S4 and S4-control: the end of the frozen two-epoch recipe, fixed before any comparison output existed.

**Each arm runs in the condition its training covered.** S4 and S4-control were fine-tuned on S2's persona dialogues, which use the no-retrieval prompt and contain no citations, so they run with the matched prompt like S0 and S2. S1 and S3 use grounded policy v1.1 (`experiments/s1_s3/integration_v1_1/`). Their S4 adapters (`experiments/s4/v1_1/`) are accepted only with a passing end-of-turn check of the same training run, adapter and code.

**Gates.** Before the full run, a GPU smoke test answers the first turn of 8 development items per arm; an arm fails if more than 25 % of its generation calls reach the token limit or if any answer is empty, and `generate` refuses an arm without a passing smoke test of the same code, data and weights. The same health rule is applied to the full run: `package` refuses to blind a run in which an arm fails it, so a broken arm cannot reach the reviewer.

**Contrasts** (paired over items, 95 % bootstrap interval): **S4 − S4-control** (DAPT; same Base family, recipe, data and prompt), S1 − S0 (grounded configuration), S2 − S0 (persona SFT), S3 − S1 (adapter within the grounded configuration), S4-control − S2 (Base versus Instruct starting model, same recipe and prompt), S4 − S2 (mixes both).

**What is reused, not rewritten.** The frozen packages are imported from their folders after their files are checked against pinned SHA-256s (`runtime/comparison_spec_v1_2.json`): S2's `verify_run` (training lineage, both epochs), `ids` (chat template) and `verify_adapter`; the integration package's `Context`, `HFBackend` and `handle`; the S4 package's `load_config`, `load_tokenizer`, `check_special_tokens` and `check_dapt_dir`; S2's `score_and_select` checks and metrics for the development scores.

## Files

| Path | Role |
|---|---|
| `runtime/comparison_spec_v1_2.json` | Arms, pins (code, data, adapters, DAPT weights, question sets), settings, health gate, contrasts |
| `runtime/harness_common.py` | Model-free parts: hashing, question sets, transcripts, blinding, batches, health, summaries |
| `runtime/compare.py` | Sol: `preflight`, `smoke`, `generate`, `package` |
| `review/scores.py` | Local: `freeze`, `unblind` |
| `review/DEV_REVIEWER_INSTRUCTIONS_v1_2.md` | Instructions given to the development reviewer (S2's rubric, unchanged) |
| `review/PRIVATE_EVALUATOR_REQUEST_v1_2.md` | Request given to the private evaluator (scores only, no free text) |
| `jobs/comparison_paths.sh`, `jobs/smoke_job.sbatch`, `jobs/comparison_job.sbatch` | Sol paths, the smoke job and the generation job |
| `tests/test_comparison_local.py` | Local tests (no model weights, no private files) |

## How it was run

The package runs on ASU's Sol cluster (one A100); paths are in `jobs/comparison_paths.sh`. Commands run from the package folder on Sol.

**Development set.**

```bash
source jobs/comparison_paths.sh && select_set dev && "$PYTHON" runtime/compare.py preflight "${SET_ARGS[@]}" "${FROZEN_ARGS[@]}" --output "$OUT/preflight"
```

Checks every pin and that the S4 tokenizers with S2's template encode all matched prompts exactly as Instruct does. Expected: `COMPARISON_PREFLIGHT_PASS dev 25 items`.

```bash
sbatch jobs/smoke_job.sbatch
```

Ends with one `HEALTH_OK`/`HEALTH_FAIL` line per arm and `COMPARISON_SMOKE_PASS 6 arms`. The smoke answers were read before the full run was submitted.

```bash
sbatch --job-name=compare-dev jobs/comparison_job.sbatch dev
```

```bash
source jobs/comparison_paths.sh && select_set dev && "$PYTHON" runtime/compare.py package "${SET_ARGS[@]}" --preflight-dir "$OUT/preflight" --generation-dir "$OUT/generation" --s2-dev-run "$S2_DEV_RUN" --output "$OUT/package"
```

Expected: six `HEALTH_OK` lines and `COMPARISON_GENERATED_NOT_SCORED dev 150 conversations`. `mechanical_summary.json` adds a reproduction check of S0 and S2 against S2's frozen development run (58/58 turns identical) and, for S1 and S3, counts of the policy v1.1 events.

The blinded batches (`package/review_batches/`) and the reviewer instructions were scored by an AI reviewer in a fresh conversation, together with S2's development keys (kept out of the repository). The arm mapping, `mechanical_summary.json`, `generation/` and `smoke/` were never sent to the reviewer. Then, locally, from this package folder (`R` is the run folder, `S2R` the S2 package):

```bash
R=../../../../results/comparison/s0_s4_v1_2/dev && S2R=../../../s2/v1_0/s2_v1_intermediate_execution_v1_0 && ../../../../.venv-demo/bin/python review/scores.py freeze --package "$R/package" --scores "$R"/returned/dev_blind_scores_batch_*.jsonl --provenance "$R/returned/reviewer_provenance.md" --keys "$S2R/local_review/development_keys.jsonl" --s2-runtime-dir "$S2R/runtime" --output "$R/scores_frozen"
```

```bash
R=../../../../results/comparison/s0_s4_v1_2/dev && S2R=../../../s2/v1_0/s2_v1_intermediate_execution_v1_0 && ../../../../.venv-demo/bin/python review/scores.py unblind --package "$R/package" --freeze-dir "$R/scores_frozen" --keys "$S2R/local_review/development_keys.jsonl" --s2-runtime-dir "$S2R/runtime" --output "$R/results"
```

`freeze` refuses any score row that is not bound to the exact transcript it scores (SHA-256 of the canonical transcript record), in input order, with valid values.

**Private benchmark (run once, after the development results were checked).** The private files live outside the repository, on the owner's computer and in a private folder on Sol (`PRIVATE_ROOT`). The private run reuses the development smoke test (same code, data and weights); no smoke test runs on private questions.

```bash
source jobs/comparison_paths.sh && select_set private && "$PYTHON" runtime/compare.py preflight "${SET_ARGS[@]}" "${FROZEN_ARGS[@]}" --private-manifest "$PRIVATE_ROOT/private_freeze_manifest_v1.json" --output "$OUT/preflight"
```

The preflight confirmed that the private manifest matches the public commitment and lists the question file's hash.

```bash
sbatch --job-name=compare-private jobs/comparison_job.sbatch private
```

```bash
source jobs/comparison_paths.sh && select_set private && "$PYTHON" runtime/compare.py package "${SET_ARGS[@]}" --preflight-dir "$OUT/preflight" --generation-dir "$OUT/generation" --output "$OUT/package"
```

The three batches were scored by the private evaluator (an AI reviewer holding the frozen benchmark protocol and keys), which returned scores only. `freeze` and `unblind` ran as above, without `--keys`. Only the aggregate `results.md` and `results.json` (per-arm averages, flag counts and contrasts; no item IDs or text) are in this repository.

## Results

| Set | Folder |
|---|---|
| Development | `results/comparison/s0_s4_v1_2/dev/` (smoke, generation, package, returned scores, frozen scores, results) |
| Private | `results/comparison/s0_s4_v1_2/private/results/` (aggregates only) |

## Limitations

- S4 and S4-control are tested without retrieval only, the condition they were trained in. Whether DAPT helps with retrieval would need S4 trained on grounded examples with citations, which is outside this project.
- S1 and S3 use policy v1.1, designed after reading development drafts of the frozen policy, and S2's epoch and the S4 arms' no-retrieval condition were also chosen after inspecting development outputs. Development results are therefore optimistic for these choices; the private benchmark is the unbiased test.
- Retrieval matters only for source questions: 2 of 58 development turns but 13 of 50 private turns. The source path was therefore barely exercised on the development set. Some private reference sources (Ion, Xenophon) are not in the retrieval index, and S1 and S3 fell back to a fixed message on 14 and 12 of 50 private turns.
- Blinding is by arm, not by kind: S1 and S3 can show cited sources and fixed fallback messages, so a reviewer can tell grounded from ungrounded answers (not which arm). The instructions say citing earns no credit by itself.
- S0/S2 and the grounded arms differ in prompt and response policy as well as retrieval; S1 − S0 measures the whole grounded configuration, not retrieval alone.
- One AI reviewer per set; no human or second rater, so no inter-rater agreement.
- 25 and 40 items detect only large differences; intervals resample items and ignore reviewer uncertainty.

## Local tests

From the repository root:

```bash
cd experiments/comparison/v1_2/s0_s4_comparison_v1_2 && ../../../../.venv-demo/bin/python -m unittest discover -s tests -v && shasum -a 256 -c SHA256SUMS.txt
```

34 tests: pins, imports, question sets, blinding, batches, packaging, private and development scoring with synthetic keys, bootstrap; S4 arms use the matched pipeline; S1 and S3 run through policy v1.1 (pinned, importing the frozen modules); the health gate fails looping or empty arms; packaging refuses an unhealthy run and writes nothing; generation needs a passing smoke test of the same code and weights; the smoke test refuses the private set; an S4 adapter is accepted only with a passing end-of-turn check of the same adapter, training run and S4 code; the summary counts of policy v1.1 events; and, with the real pinned tokenizers, the S4-control tokenizer with S2's template encodes all 25 development items exactly as Instruct does (and the shipped Base template does not). Model generation is not exercised locally; the Sol smoke test is its first real check.
