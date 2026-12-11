# AI Avatar: A Source-Grounded Socratic Dialogue System

**CSE 593 Applied Project** · M.S. Robotics and Autonomous Systems (Artificial Intelligence) · Arizona State University · Fall 2026
Author: Sarthak Pandey · Advisor: Professor Hasan Davulcu

A spoken dialogue partner modelled on the Socrates of Plato's dialogues. It questions rather than lectures, stays faithful to what Plato actually wrote, and runs entirely on one laptop: speech recognition, a 4-billion-parameter language model, verified retrieval, a safety layer, speech synthesis and a lip-synced 3D face. Alongside the system, the project runs a controlled, blinded study of what actually makes a small model a better Socratic agent: domain-adaptive pre-training (DAPT), persona fine-tuning, or retrieval with verification.

| Deliverable | Where |
|---|---|
| Final report (24 pages) | [`docs/report/CSE593_Final_Report.pdf`](docs/report/CSE593_Final_Report.pdf) |
| Project summary (4 pages) | [`docs/report/CSE593_Project_Summary.pdf`](docs/report/CSE593_Project_Summary.pdf) |
| Voice demo | [`apps/voice_demo_v1_0/`](apps/voice_demo_v1_0/); the live public link is supplied with the submission |

![Architecture](docs/report/figures/fig01_architecture.svg)

## Key results

| Finding | Evidence |
|---|---|
| **Grounding protects source fidelity** | 0 serious source errors for both grounded systems, against 9–10 for every ungrounded system (private benchmark, 50 turns, blinded review) |
| **DAPT at micro scale adds no measurable value** | S4 − S4-control = +0.03 on a 0–2 scale, 95 % CI −0.09 to +0.15 (9 better, 26 tied, 5 worse), an informative null |
| **A good prompt matches a persona fine-tune** | No persona adapter improved on the prompted Instruct model, with or without retrieval |
| **Evidence windows nearly double retrieval quality** | Hit@4 0.275 → 0.500 on 40 new gold questions (10 improved, 1 worsened; exact p = 0.012) |
| **A trained checker catches misreadings** | FactCG flagged 21 of 22 constructed misreadings; chosen by a pre-registered rule |
| **A small judge approaches human agreement on theme evidence** | Three-way κ 0.42 for the single-prompt judge against 0.46 human–human (120 held-out items, two annotators); the single prompt beat a decomposed prompt on macro-F1 (difference −0.10, 95 % CI −0.17 to −0.02) |
| **Sensitive and precise crisis detection** | 39 of 40 held-out crisis messages caught, 0 of 40 near misses flagged, 0 of 60 ordinary turns flagged |
| **Responsive on a laptop** | Median 2.2 s until Socrates starts speaking; speech recognition 0.21 s; 60/60 spoken test questions transcribed exactly |

<p>
<img src="docs/report/figures/fig03_forest.svg" alt="Paired contrasts on the private benchmark" width="49%">
<img src="docs/report/figures/fig04_grounding.svg" alt="Grounding and source errors" width="49%">
</p>
<p>
<img src="docs/report/figures/fig05_retrieval.svg" alt="Retrieval ladder" width="49%">
<img src="docs/report/figures/fig10_heldout_kappa.svg" alt="Held-out theme judging" width="49%">
</p>

## The study

Six systems share Qwen3-4B models in BF16 with greedy decoding (at most 384 new tokens):

| System | Starting model | Adds | Answers with |
|---|---|---|---|
| S0 | Qwen3-4B-Instruct-2507 | — | Persona prompt |
| S1 | Instruct | BM25 retrieval over Jowett's Plato, grounded policy with citation and quotation checks | Grounded prompt |
| S2 | Instruct | Persona QLoRA adapter (153 Socratic dialogues) | Persona prompt |
| S3 | Instruct | Ability-recovery persona adapter | Grounded prompt |
| S4 | DAPT checkpoint (Qwen3-4B-Base continued on 247k tokens of Plato and Xenophon) | Persona adapter, S2 recipe, trainable chat-token rows | Persona prompt |
| S4-control | Qwen3-4B-Base | Identical adapter recipe | Persona prompt |

**S4 − S4-control isolates DAPT**: same Base family, recipe, data and prompt; only the starting weights differ. Building chat adapters on the Base family surfaced a general issue: the chat-control tokens have untrained embedding rows there, so a LoRA-only adapter cannot learn to end its turn. Both Base-family adapters therefore also train those two rows (`experiments/s4/v1_1/`).

**Private benchmark** (40 items, 50 user turns, 10 rubric dimensions, frozen and hash-pinned before any system answered; each system answered once):

| Contrast | What it measures | Difference | 95 % interval | Better / tie / worse |
|---|---|---:|---|---|
| **S4 − S4-control** | **DAPT** | **+0.03** | −0.09 to 0.15 | 9 / 26 / 5 |
| S1 − S0 | Grounded configuration | −0.12 | −0.30 to 0.07 | 10 / 19 / 11 |
| S2 − S0 | Persona adapter | −0.16 | −0.35 to 0.04 | 8 / 18 / 14 |
| S3 − S1 | Adapter within the grounded configuration | −0.16 | −0.34 to 0.02 | 6 / 21 / 13 |
| S4-control − S2 | Base versus Instruct starting model | +0.03 | −0.20 to 0.24 | 14 / 17 / 9 |
| S4 − S2 | DAPT-Base versus Instruct | +0.06 | −0.17 to 0.29 | 15 / 16 / 9 |

Item score: mean of the applicable rubric dimensions (0–2). Full tables: `results/comparison/s0_s4_v1_2/`.

## After the study: measured improvements

Each improvement is a new, separately named version with its own instrument, frozen and hash-pinned before its run.

- **I-1 Sources mode v2** (`experiments/i1_sources/`): hybrid BM25 + dense retrieval over evidence windows with reciprocal rank fusion, follow-up rewriting, dialogue-act tags so that Socrates' questions are never presented as his assertions, and a FactCG support check of every cited sentence.
- **I-2 Conversation mode v2** (`experiments/i2_conversation/`): a rule-based selector of one Socratic move per turn, and a commitment record in the tradition of Hamblin's commitment stores (24/24 recorded commitments correct on planted dialogues).
- **I-3 Scenario suite** (`experiments/scenario_suite/`): 12 scripted whole conversations with per-turn checks, deterministic transcripts and blind review (κ = 0.90 between automatic checks and reviewer); the regression gate for future changes.
- **P1A theme layer** (`experiments/p1a_rescore/`, `experiments/p1a_heldout/`): the advisor's Theme → Claim → Stance workflow applied to Plato, with 12 frozen theme contracts, a re-analysed calibration pilot and a pre-registered two-annotator held-out evaluation of model judges (144 items, 116 passages, stratified by sampling method).

## The voice demo

`apps/voice_demo_v1_0/` is a FastAPI server and browser page. Whisper small.en transcribes speech, Qwen3-4B-Instruct-2507 answers in **Conversation** mode (fast, spoken style) or **Sources** mode (retrieves Plato's text and verifies citations and quotations before answering), Kokoro-82M speaks sentence by sentence, and a TalkingHead/three.js face lip-syncs to the voice's own word timings. A crisis screen runs before every answer.

Public mode adds an access-keyed link through a tunnel to the laptop, signed visitor cookies, a host allow-list, a content security policy, a fair queue for the single model, and a launcher that monitors and repairs the server and tunnel every 30 seconds.

```bash
cd apps/voice_demo_v1_0 && ../../.venv-demo/bin/python -m avatar_demo.server
```

Then open `http://127.0.0.1:8000`. For a public link:

```bash
cd apps/voice_demo_v1_0 && ../../.venv-demo/bin/python -m avatar_demo.share
```

Setup, model pins and every measurement are in [`apps/voice_demo_v1_0/README.md`](apps/voice_demo_v1_0/README.md). Developed on an Apple M5 laptop with 32 GB of memory.

## Repository layout

| Path | Contents |
|---|---|
| `apps/voice_demo_v1_0/` | The voice avatar: server, browser page, face, speech, safety and public-link layers, tests |
| `experiments/comparison/v1_2/` | The blinded S0–S4 comparison: generation, health gates, blinding, score freezing, unblinding |
| `experiments/s1_s3/`, `s2/`, `s4/` | Grounded runtime and policy; persona fine-tuning and recovery; DAPT-based S4 with trainable chat-token rows |
| `experiments/i1_sources/`, `i2_conversation/`, `scenario_suite/` | The three post-study improvements and their pre-registered instruments |
| `experiments/p1a_rescore/`, `p1a_heldout/` | Theme-layer calibration re-analysis and held-out evaluation |
| `experiments/dialogue_foundation/` | Conversational foundation study |
| `src/` | Corpus preparation, inference, retrieval, theme-structure and evaluation code used by the frozen packages |
| `configs/` | S0, S1 and DAPT configurations (the S0 prompt is pinned by SHA-256) |
| `data/` | Source texts (Project Gutenberg), normalized corpus, passages, theme contracts and manifests |
| `results/` | Run records of every experiment, each pinning the code, data and weights that produced it |
| `docs/report/` | Final report, summary, figures and the script that generates every figure from `results/` |
| `docs/qa/` | System tests, held-out safety sets, long-conversation and repetition studies, face measurements |
| `docs/` (other) | Methods, data specifications, P1A protocols, architecture and the literature review |
| `jobs/` | Slurm jobs for the P1A studies on ASU Sol |
| `tests/` | Unit tests for `src/` |

## Evaluation integrity

- **Pre-registration.** Every instrument and decision rule was frozen before the system it measured produced an answer.
- **Hash pinning.** Weights, prompts, item sets, labels, scripts and outputs are pinned by SHA-256; each package verifies its own checksums before running.
- **Blinding.** Answers carry blind IDs in shuffled order; mappings stay apart from reviewers until scores are frozen. Annotators never saw model outputs or each other's labels before freezing.
- **Score binding.** Each score carries the SHA-256 of the transcript it scores; the freeze step rejects any mismatch.
- **Private benchmark.** Questions and keys were committed by hash before any system answered. They are kept outside this repository; only aggregate results are included.
- **Immutable versions.** Frozen packages are never edited; a new version is a new folder that imports and pins the earlier one.
- **Traceable figures.** `python3 docs/report/build/figures.py` regenerates every figure in the report from the run records and writes `figdata.json` with each plotted value and its source.

## Reproducing

Training and generation for S0–S4 and the theme judges ran on ASU's Sol cluster (NVIDIA A100); the demo, the improvement instruments and all scoring, freezing and unblinding ran on the laptop. Each package README lists the exact commands. Model weights and adapters are downloaded at pinned revisions and are not redistributed here.

Local tests (no GPU needed), from the repository root:

```bash
.venv/bin/python -m unittest discover -s tests
```

```bash
cd apps/voice_demo_v1_0 && ../../.venv-demo/bin/python -m unittest discover -s tests
```

Every experiment package is tested the same way from its own folder.

## Scope

The S0–S4 comparison used a blinded AI reviewer with frozen rubrics and keys; the scenario suite used a blind human reviewer; the theme gold set used two human annotators with adjudication. Sample sizes (40 private items, 40 gold questions, 8 planted dialogues, 12 scenarios, 120–144 held-out theme items) are sized to detect large and moderate effects. S4 was compared in the no-retrieval condition its training data covered. Next steps are listed in section 11 of the report.

## Data and model licences

- Source texts: Plato (tr. B. Jowett) and Xenophon (tr. H. G. Dakyns) from Project Gutenberg, public domain in the United States.
- Models: Qwen3-4B-Instruct-2507 and Qwen3-4B-Base (Apache-2.0), Whisper small.en (MIT), Kokoro-82M (Apache-2.0), bge-small-en-v1.5 (MIT), FactCG-DeBERTa-v3-Large (MIT).
- Face: TalkingHead and three.js (MIT, licences in `apps/voice_demo_v1_0/web/vendor/`); head built from MakeHuman CC0 assets.

## Use of generative AI

Generative AI tools were used in this project with the instructor's approval, as coding and writing assistants and as a blinded reviewer under frozen rubrics. The author designed and ran the experiments, labelled data, made every methodological decision and reviewed all results.
