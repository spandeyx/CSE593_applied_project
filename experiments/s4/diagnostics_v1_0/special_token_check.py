"""Read-only check of the chat special-token embedding rows (CPU, no generation).

Qwen3-4B ties its output layer to the input embeddings, so the score of a token is the dot
product of the model's last hidden state with that token's embedding row. If the rows of
<|im_end|> / <|im_start|> were never trained in a model, fine-tuning with LoRA alone (which does
not touch the embedding) cannot make the model emit them, and junk tokens win instead.

For each model it prints: the norms of the three special-token rows against the norm
distribution of all rows, and which tokens score highest against the <|im_end|> row itself
(if <|im_end|> is not first, a hidden state pointing at it emits something else).

Usage on Sol (as a small CPU job, about 3 GB of memory):
  $PYTHON special_token_check.py <model_dir> [<model_dir> ...]
"""
import json
import sys
from pathlib import Path

import torch
from safetensors import safe_open
from transformers import AutoTokenizer

IDS = {"<|endoftext|>": 151643, "<|im_start|>": 151644, "<|im_end|>": 151645}
KEY = "model.embed_tokens.weight"


def embedding(model_dir: Path) -> torch.Tensor:
    index = model_dir / "model.safetensors.index.json"
    file = model_dir / (json.loads(index.read_text())["weight_map"][KEY] if index.exists() else "model.safetensors")
    with safe_open(str(file), framework="pt") as f:
        return f.get_tensor(KEY)  # kept in its stored precision (BF16); converted chunk by chunk below


def chunked(e: torch.Tensor, fn, size: int = 8192) -> torch.Tensor:
    """fn applied to float32 chunks of rows, so memory stays near the stored matrix."""
    return torch.cat([fn(e[i : i + size].float()) for i in range(0, e.shape[0], size)])


def check(model_dir: Path) -> None:
    tok = AutoTokenizer.from_pretrained(str(model_dir), local_files_only=True)
    for name, i in IDS.items():
        assert tok.convert_tokens_to_ids(name) == i, name
    e = embedding(model_dir)
    norms = chunked(e, lambda x: x.norm(dim=1))
    used = norms[: len(tok) - len(tok.get_added_vocab())]  # ordinary vocabulary rows
    q = torch.quantile(used, torch.tensor([0.01, 0.5, 0.99]))
    print(f"\n== {model_dir}")
    print(f"rows {e.shape[0]} x {e.shape[1]}; ordinary-row norm p1 {q[0]:.3f}  median {q[1]:.3f}  p99 {q[2]:.3f}")
    for name, i in IDS.items():
        rank = int((used < norms[i]).sum())
        print(f"{name:14} id {i}  norm {norms[i]:.4f}  (percentile {100 * rank / len(used):.1f} of ordinary rows)")
    target = e[IDS["<|im_end|>"]].float()
    scores = chunked(e, lambda x: x @ target)
    top = torch.topk(scores, 12)
    print("tokens scoring highest against the <|im_end|> row (score = row . im_end row):")
    for s, i in zip(top.values.tolist(), top.indices.tolist()):
        print(f"   {i:7d}  {s:9.4f}  {tok.convert_ids_to_tokens(i)!r}  decodes as {tok.decode([i])!r}")
    pos = int((scores > scores[IDS['<|im_end|>']]).sum())
    print(f"<|im_end|> itself ranks {pos + 1} of {e.shape[0]}")


if __name__ == "__main__":
    for d in sys.argv[1:]:
        check(Path(d))
        sys.stdout.flush()
