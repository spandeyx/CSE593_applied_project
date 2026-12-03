# DAPT Pilot Protocol v0.1

**Project:** AI Avatar — Source-Grounded Socratic Dialogue System  
**Experiment:** `qwen3_4b_dapt_pilot_v0.1`  
**Status:** PRE-REGISTERED WORKING PILOT DESIGN (before any Qwen3-4B optimizer step)

## Frozen corpus and split

The verified normalized corpus contains **282,032 exact Qwen3 source tokens** across
13 works.

The DAPT split is frozen **at the work level before chunking**:

- Train: **11 works / 247,184 source tokens**
- Validation: **2 works / 34,848 source tokens**
- Validation share: **12.356%**

Validation works:

1. Plato — *Lysis*: **11,756 tokens**
2. Xenophon — *Symposium*: **23,092 tokens**

### Why these two works?

The selection policy was fixed as follows: choose exactly one Platonic and one
Xenophontic work, target a 12.5% validation share of the full tokenized corpus,
and choose the eligible pair whose combined token share is closest to that target.
The pair *Lysis* + *Symposium* yields **12.356%**, the closest eligible pair.

This is a deterministic token-balance rule rather than a hand-selected result-based
split. It also ensures that both source traditions are represented in held-out
domain validation.

The split is now frozen. It must not be changed after viewing DAPT results.

## Model

- `Qwen/Qwen3-4B-Base`
- pinned revision:
  `906bfd4b4dc7f14ee4320094d8b41684abff8539`
- full-parameter causal-LM continued pretraining
- no LoRA/QLoRA in the DAPT intervention

The official Qwen model card describes Qwen3-4B-Base as a 4.0B causal language
model and recommends Transformers 4.51.0 or newer.

## Sequence construction

- tokenize each work independently;
- verify every source hash and frozen exact token count;
- append one EOS token at the end of each work;
- chunk to **2,048 tokens**;
- never pack tokens across work boundaries;
- retain the final partial chunk;
- validation is never used for optimizer updates.

Expected from the currently frozen source counts:

- roughly **126 train chunks**
- roughly **18 validation chunks**

The exact prepared-dataset metadata is generated on the machine that loads the
pinned tokenizer and must be archived with the run.

## Pilot optimization configuration

- maximum corpus passes: **5 epochs**
- learning rate: **5e-6**
- scheduler: **cosine**
- warmup: **5% of optimizer steps**
- weight decay: **0.1**
- per-device train batch: **1 sequence**
- gradient accumulation: **4**
- effective nominal token batch for full chunks: **8,192 tokens/update**
- BF16: **on**
- TF32: **on**
- gradient checkpointing: **on**
- gradient clipping: **1.0**
- optimizer: **fused AdamW**
- seed: **20260924**

These are pilot settings, not claimed optimal hyperparameters. The goal is a
conservative feasibility experiment on the small corpus while limiting overfitting.

## Mandatory baseline

Before the first optimizer step, evaluate the untouched pinned base checkpoint on
the frozen validation set. Save its loss and perplexity.

This baseline is necessary because a falling training loss alone cannot demonstrate
domain generalization.

## Stopping criteria

Training stops at the earliest of:

1. **5 complete epochs**, or
2. **two consecutive epoch-level validation evaluations without a new lower
   validation loss**, or
3. a **non-finite training/evaluation loss** or unrecoverable runtime failure.

The best checkpoint is the checkpoint with minimum frozen validation loss, not the
final epoch by default.

## Promotion criterion

The DAPT branch is not promoted merely because training loss decreases.

Minimum pilot requirement:

- the best DAPT checkpoint must have lower frozen held-out validation loss than the
  untouched base checkpoint.

That is a necessary but not sufficient condition for declaring DAPT useful.
General-domain retention and the later controlled downstream comparison remain
separate gates.

## Smoke test

Before the full pilot, run exactly **5 optimizer steps** on the target GPU using the
same model and data pipeline.

The smoke test checks:

- model loading;
- GPU memory;
- forward/backward pass;
- full-parameter gradients;
- optimizer step;
- checkpoint/logging path;
- throughput.

Smoke-test metrics must not be reported as experimental DAPT results.

## Change control

Any change to the following creates a new pilot version:

- train/validation work assignment;
- normalized source version;
- tokenizer/model revision;
- sequence length or cross-document packing rule;
- optimizer or learning rate;
- maximum epochs / early-stopping rule;
- full-parameter vs parameter-efficient training method.

Do not silently edit v0.1 after observing results.
