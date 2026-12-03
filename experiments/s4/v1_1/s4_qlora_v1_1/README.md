# S4 and S4-control QLoRA package v1.1

Trains the two arms that isolate domain-adaptive pre-training (DAPT). Both use S2's persona fine-tuning recipe; only the starting weights differ:

| Arm | Starting weights | Training |
|---|---|---|
| `s4` | DAPT pilot checkpoint (`results/dapt/qwen3_4b_dapt_pilot_v0.1/pilot/best_model` on Sol) | S2 recipe + 2 chat-token rows |
| `s4_control` | Qwen3-4B-Base @ `906bfd4b4dc7f14ee4320094d8b41684abff8539` | Identical |

So `s4` − `s4_control` measures the effect of DAPT alone.

## Design: trainable chat-token rows

S2 fine-tunes Qwen3-4B-Instruct, whose chat tokens are already trained. S4 and S4-control start from the Base family, where they are not. `experiments/s4/diagnostics_v1_0/special_token_check.py` (CPU, read-only) measured this on Sol:

| Model | `<|im_end|>` row norm | `<|im_end|>` rank against its own row |
|---|---|---|
| Qwen3-4B-Instruct-2507 (S0–S3) | 0.52 | 1 |
| Qwen3-4B-Base (S4-control) | 0.357 (bottom 0.2 % of rows) | 22,621 |
| DAPT checkpoint (S4) | 0.357 | 22,612 |

The rows of `<|im_start|>` and `<|im_end|>` are untrained in the Base family, and the DAPT pilot did not train them either. Qwen3-4B ties its output layer to the embedding, so a token can only be produced through its row. LoRA changes the attention and feed-forward layers, not these rows, so a LoRA-only adapter cannot learn to end a turn. This package therefore also trains the two rows (the lines marked `v1.1` in `runtime/s4_train.py`):

- **Two trainable rows**, ids 151644 and 151645, via PEFT `trainable_token_indices`. These are the only special tokens in S2's 178 training sequences: 864 each in the inputs, and `<|im_end|>` ends all 343 supervised spans. Preflight re-checks this. The output layer is tied to the same rows; a check refuses any run where it is not.
- **Their own optimizer group:**
  - Learning rate **5e-4** with S2's schedule shape. The rule behind it: Adam moves a coordinate by at most about the learning rate per update, and S2's schedule sums to 40.9 over 78 updates. At 5e-4 a row can move by at most about one median Base row length (1.04 against 1.16); S2's 3e-5 would allow only 0.06.
  - No weight decay: the trainable values are the rows themselves, and decay would shrink them.
  - Their own gradient clipping, so the LoRA update is clipped exactly as in S2.
- **The LoRA part is S2's:** same data, rate, schedule, clipping, seed and epoch count. A test checks the LoRA learning rate at all 78 steps.
- **Records:** teacher-forced end-of-turn recall and premature-end rate on the 25 development dialogues at baseline and after each epoch; row norms before and after.

## End-of-turn gate (`check` mode)

Runs on the epoch-02 adapter, loaded on BF16 weights with stop tokens 151645/151643 exactly as the comparison loads S4:

- an adapter probe (switched off = Base exactly, switched on = changed);
- teacher-forced counts;
- the first answer to each of the 25 development dialogues.

**Pass rule:** at most 25 % of answers reach the token limit, and none is empty (the comparison's health rule). It also reports answers containing stray non-Latin tokens, stop tokens and mean words, and writes `answers.jsonl` for reading. The S0–S4 comparison v1.2 accepts an S4 adapter only with a passing check of the same run, adapter and code.

Both arms passed (`END_OF_TURN_PASS`; teacher-forced end-of-turn recall 0.966 for `s4` and 0.983 for `s4_control`). Records: `results/s4/v1_1/`.

## Local evidence

On a Mac, with the same torch 2.14.1, transformers 5.17.0 and PEFT 0.22.0 as Sol (only 4-bit loading needs CUDA):

- **Tiny Qwen3 tests:** a 2-layer model with the real 151,936-token vocabulary, tied embeddings and the real Base tokenizer files.
  - Only the two rows and LoRA train; every other row stays bit-identical.
  - The output layer uses the same rows.
  - A switched-off adapter gives exactly the Base output.
  - A reloaded adapter gives identical outputs, with the tie restored.
  - The `check` mode runs end to end (lineage, BF16 load, probe, 58 teacher-forced end positions, 25 generations, records) and correctly **fails** the untrained tiny model.
- **Full preflight** with the real tokenizers: token parity 178/178 for both arms; special tokens exactly `<|im_start|>` 864 and `<|im_end|>` 864 in the inputs, `<|im_end|>` 343 in the labels.

From the repository root:

```bash
cd experiments/s4/v1_1/s4_qlora_v1_1 && ../../../../.venv-demo/bin/python -m unittest discover -s tests && S4_LOCAL_PREFLIGHT=1 ../../../../.venv-demo/bin/python -m unittest tests.test_s4_local.LocalPreflightTests
```

## On Sol

Paths are in `jobs/s4_paths.sh`. Preflight runs on the login node; then one GPU job per arm runs smoke (2 updates) → train (78 updates) → check, each step refusing to start unless the previous one passed. Outputs go to `runs/<arm>_{smoke,train,check}_v1_1`, and nothing is ever overwritten. Adapter weights stay on Sol; this repository holds the training and check records.

## Limitations

- S4 and S4-control train 5,120 more values (two rows of 2,560) than S2, which needs none because Instruct's rows are trained. This is a necessary difference between Base-family and Instruct-family fine-tuning, and it is reported with the S4-control − S2 contrast.
- The token-row learning rate comes from the rule above, not from a search.
