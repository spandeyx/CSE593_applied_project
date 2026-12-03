"""Measure local generation speed (load time, prefill latency, decode rate).

python -m avatar_demo.bench [--runs 3] [--max-new-tokens 256]

Prefill latency is measured as a 1-token generation; the decode rate is
(tokens - 1) / (full time - prefill time). Results go to runtime_outputs/bench/.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys

from .config import DemoConfig, load_system_prompt
from .runtime import OUTPUT_DIR, load_backend, stamp

PROMPTS = [
    "What is courage?",
    "Is it ever right to break a law you believe is unjust? Explain your reasoning step by step.",
    "Can a person who knows what is good still choose to do wrong? Discuss briefly.",
]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--max-new-tokens", type=int, default=256)
    p.add_argument("--device", choices=["auto", "mps", "cuda", "cpu"])
    a = p.parse_args(argv)
    cfg = DemoConfig().with_overrides(device=a.device)
    backend = load_backend(cfg)
    system = load_system_prompt(cfg.repo_root)
    warm = backend.prepare(system, [], "Hello.")
    backend.generate(warm, max_new_tokens=8)  # warm-up (kernel compilation, caches)
    rows = []
    for i in range(a.runs):
        prepared = backend.prepare(system, [], PROMPTS[i % len(PROMPTS)])
        first = backend.generate(prepared, max_new_tokens=1)
        full = backend.generate(prepared, max_new_tokens=a.max_new_tokens)
        decode_s = max(full["elapsed_seconds"] - first["elapsed_seconds"], 1e-6)
        rows.append(
            {
                "prompt_tokens": prepared.input_tokens,
                "prefill_seconds": first["elapsed_seconds"],
                "generated_tokens": full["generated_tokens"],
                "total_seconds": full["elapsed_seconds"],
                "decode_tokens_per_second": round((full["generated_tokens"] - 1) / decode_s, 2),
            }
        )
        print(json.dumps(rows[-1]), flush=True)
    summary = {
        "backend": backend.info,
        "runs": rows,
        "median_prefill_seconds": statistics.median(r["prefill_seconds"] for r in rows),
        "median_decode_tokens_per_second": statistics.median(r["decode_tokens_per_second"] for r in rows),
    }
    out = OUTPUT_DIR / "bench" / f"bench_{stamp()}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2, default=str) + "\n", encoding="utf-8")
    print(
        f"load_seconds={backend.info['load_seconds']} "
        f"median_prefill_s={summary['median_prefill_seconds']} "
        f"median_decode_tok_s={summary['median_decode_tokens_per_second']}\nSaved: {out}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
