# A Socratic Dialogue Partner: Retrieval, Persona Fine-Tuning and Domain-Adaptive Pre-Training

CSE 593 Applied Project, M.S. in Robotics and Autonomous Systems (Artificial Intelligence), Arizona State University.

This project builds a conversational partner modelled on Plato's Socrates, and runs a controlled study of what makes it better. The partner questions the user's claims rather than lecturing, and can ground source questions in Plato's dialogues.

1. **Research question.** Does each ingredient improve the dialogue partner: retrieval of source passages, persona fine-tuning, and domain-adaptive pre-training (DAPT) on the Socratic corpus? The study compares six systems (S0–S4 and a control) on the same questions, scored blind.
2. **Deliverable.** A voice demo that runs entirely on one laptop: speech in, Socratic answer, speech out (`apps/voice_demo_v1_0/`).

## Systems compared

All systems use Qwen3-4B models (Apache-2.0), BF16, greedy decoding, at most 384 new tokens per answer.

| System | Starting model | Adds | Prompt and pipeline |
|---|---|---|---|
| S0 | Qwen3-4B-Instruct-2507 | — | Persona prompt, no retrieval |
| S1 | Instruct | Retrieval (BM25 over Jowett's Plato) and a grounded response policy with citation checks | Grounded |
| S2 | Instruct | Persona QLoRA adapter (153 Socratic dialogues) | Persona prompt, no retrieval |
| S3 | Instruct | Persona adapter (ability-recovery variant) | Grounded |
| S4 | DAPT checkpoint (Qwen3-4B-Base continued on 247k tokens of Plato and Xenophon) | Persona adapter, S2 recipe | Persona prompt, no retrieval |
| S4-control | Qwen3-4B-Base | Same adapter recipe | Same as S4 |

**S4 − S4-control isolates DAPT:** the same Base family, adapter recipe, data and prompt; only the DAPT starting weights differ. Because the chat tokens are untrained in the Base family, both adapters also train those two embedding rows (`experiments/s4/v1_1/`).

## Results

Answers were blinded by system, scored by an AI reviewer against frozen rubrics and keys, frozen (every score bound to the SHA-256 of the transcript it scores), and only then unblinded. Contrasts are paired over items with 95 % bootstrap intervals.

**Private final benchmark** (40 items, 50 user turns, 10-dimension rubric; run once):

| Contrast | What it measures | Difference | 95 % interval | Better / tie / worse |
|---|---|---:|---|---|
| **S4 − S4-control** | **DAPT** | **+0.03** | −0.09 to 0.15 | 9 / 26 / 5 |
| S1 − S0 | Grounded configuration | −0.12 | −0.30 to 0.07 | 10 / 19 / 11 |
| S2 − S0 | Persona adapter | −0.16 | −0.35 to 0.04 | 8 / 18 / 14 |
| S3 − S1 | Adapter within the grounded configuration | −0.16 | −0.34 to 0.02 | 6 / 21 / 13 |
| S4-control − S2 | Base versus Instruct starting model | +0.03 | −0.20 to 0.24 | 14 / 17 / 9 |
| S4 − S2 | DAPT-Base versus Instruct | +0.06 | −0.17 to 0.29 | 15 / 16 / 9 |

Item score: mean of the applicable rubric dimensions (0–2).

**Findings.**

- **DAPT gave no measurable gain.** On the 0–2 scale, the private interval rules out a gain larger than 0.15 or a loss larger than 0.09. The development set points the same way (−0.3, interval −0.7 to 0.1).
- **Grounding trades coverage for source safety.** Every ungrounded system made 9–10 serious source errors on the private set; the grounded systems S1 and S3 made none. In exchange, they scored lower on claim support, knowledge and task relevance, because they fell back to a fixed message on 12–14 of 50 turns.
- **The persona adapters did not improve on the prompted Instruct model**, with or without retrieval; all intervals include zero.

Development set (25 items, 58 user turns, S2's 4-dimension rubric), family-weighted primary score (0–2): S0 1.24, S1 1.37, S2 1.00, S3 1.00, S4 0.74, S4-control 1.05. The development set informed some design choices (see Limitations), so the private benchmark is the deciding test.

Full tables: `results/comparison/s0_s4_v1_2/private/results/results.md` and `results/comparison/s0_s4_v1_2/dev/results/results.md`.

## Repository layout

| Path | Contents |
|---|---|
| `apps/voice_demo_v1_0/` | The voice demo: local FastAPI server, browser page, on-device speech recognition (Whisper) and speech synthesis (Kokoro) |
| `experiments/comparison/v1_2/` | The blinded S0–S4 comparison: generation, health gates, blinding, score freezing, unblinding |
| `experiments/s1_s3/` | Grounded runtime for S1/S3 (`integration_v1_0`, frozen) and the grounded response policy v1.1 |
| `experiments/s2/` | Persona fine-tuning (S2), its development evaluation and the ability-recovery study behind S3's adapter |
| `experiments/s4/` | S4 and S4-control adapters with trainable chat-token rows, and the special-token diagnostic |
| `experiments/dialogue_foundation/` | Conversational foundation study (bundle 1) |
| `src/` | Corpus preparation, S0/S1 inference, retrieval and evaluation code used by the frozen packages |
| `configs/` | S0, S1 and DAPT configurations |
| `data/` | Source texts (Project Gutenberg), normalized corpus, passage and theme structure, data manifests |
| `results/` | Run records and results of every included experiment |
| `docs/` | Methods, data specifications, stage runbooks, the literature review and the P1A evidence-mapping studies (`docs/p1a/`) |
| `jobs/` | Slurm jobs for the P1A studies on ASU Sol |
| `tests/` | Unit tests for the code in `src/` |

Each experiment package is self-describing: a README, pinned SHA-256 checksums (`SHA256SUMS.txt`) and local tests. Frozen packages are never edited; new versions are new folders that import and pin the earlier ones.

## Running the demo

Requirements: macOS on Apple silicon (or another machine with enough memory for a 4B model), Python 3.11 or later. Setup and use are described in `apps/voice_demo_v1_0/README.md`; in short, from the repository root after setup:

```bash
cd apps/voice_demo_v1_0 && ../../.venv-demo/bin/python -m avatar_demo.server
```

then open `http://127.0.0.1:8000`.

## Reproducing the study

Training and generation ran on ASU's Sol cluster (NVIDIA A100); scoring, freezing and unblinding ran locally. Each package README lists the exact commands, and the run records in `results/` pin the code, data and weights that produced them. Model weights and adapters are not in the repository.

Local tests (no GPU needed), from the repository root:

```bash
.venv/bin/python -m unittest discover -s tests
```

```bash
cd apps/voice_demo_v1_0 && ../../.venv-demo/bin/python -m unittest discover -s tests
```

```bash
cd experiments/comparison/v1_2/s0_s4_comparison_v1_2 && ../../../../.venv-demo/bin/python -m unittest discover -s tests
```

The other packages are tested the same way from their own folders. The S2 packages' `test_local.py` scripts also need material kept out of the repository (the development scoring keys, private screening files) or the original Sol run folders; their READMEs say which.

## Evaluation integrity

- **Blinding.** Each answer got a blind ID; item order and the order of the six answers within each item were shuffled. The mapping was kept apart from the reviewer and opened only after the scores were frozen.
- **Score binding.** Each returned score carries the SHA-256 of the transcript it scores; the freeze step rejects any score that does not match.
- **Private benchmark.** Its questions and keys were frozen and publicly committed by hash before any system answered them. Each system answered once. The questions, keys and answers are not in this repository; only aggregate results are.
- **Health gates.** A smoke test and a full-run check (token-limit hits and empty answers) stop a malfunctioning system before it reaches the reviewer.

## Limitations

- One AI reviewer per question set; no human rater, so no inter-rater agreement.
- Small samples: 25 development and 40 private items detect only large differences.
- The development set informed design choices: the S2 adapter epoch, the grounded response policy v1.1, and running S4 without retrieval. Development results are optimistic for these choices.
- S4 is tested without retrieval only, the condition its training data covered.
- Source questions were rare in the development set (2 of 58 turns) but common in the private set (13 of 50), and some private reference works (Ion, Xenophon) are not in the retrieval index.
- The frozen v1.0 citation checks have known false positives (the title *Apology* matches a source-language pattern; interval notation such as `[10:00, 10:25)` is read as bracket syntax). They are kept unchanged in the study.

## Data and model licences

- Source texts: Plato (tr. B. Jowett) and Xenophon (tr. H. G. Dakyns) from Project Gutenberg, public domain in the United States.
- Models: Qwen3-4B-Instruct-2507 and Qwen3-4B-Base (Apache-2.0), Whisper small.en (MIT), Kokoro-82M (Apache-2.0). Weights are downloaded at pinned revisions and verified by SHA-256; they are not redistributed here.

## Use of generative AI

The use of generative AI in this project was approved by the instructor. AI coding assistants were used to help write code, tests and documentation; all designs, runs and results were reviewed by the author. Blinded scoring was done by an AI reviewer (OpenAI ChatGPT), as recorded in each `reviewer_provenance.md`.
