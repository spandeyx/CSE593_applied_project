"""Local model backend for Apple GPU (MPS), CUDA or CPU.

Interface: the same `prepare` / `generate` shape as the research integration's
`Backend` protocol (experiments/s1_s3/.../runtime/integration_core.py:32-34),
so later grounded turn logic can use either backend.

Parity with the research S0/S1 runtimes (src/inference/s0_cli_v0_2.py):
- native chat template, add_generation_prompt=True, enable_thinking=False
  (TypeError fallback), rendered to text and tokenized with add_special_tokens=False;
- oldest complete user/assistant pairs dropped until the prompt fits;
- greedy decoding, use_cache=True, pad_token_id = tokenizer EOS;
- decode new tokens with skip_special_tokens=True, then strip.
Deliberate differences (see README): MPS device, explicit EOS-aware limit flag,
a generation lock for concurrent callers.
"""

from __future__ import annotations

import hashlib
import os
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config import DemoConfig
from .model_identity import check_snapshot

CONTROL_TOKENS = ("<|im_start|>", "<|im_end|>", "<|endoftext|>")
# Maximum wait for the next streamed text fragment (covers prompt processing).
STREAM_TIMEOUT_SECONDS = 120.0
REPEAT_NGRAM_TOKENS = 8  # the repeat guard blocks copying this many tokens (about six words) from an earlier answer


def ngram_table(sequences: list[list[int]], n: int) -> dict[tuple[int, ...], set[int]]:
    """Map each (n-1)-token prefix in `sequences` to the tokens that followed it."""
    table: dict[tuple[int, ...], set[int]] = {}
    for seq in sequences:
        for k in range(len(seq) - n + 1):
            table.setdefault(tuple(seq[k : k + n - 1]), set()).add(seq[k + n - 1])
    return table


class InputBudgetError(ValueError):
    """The current turn alone does not fit into max_input_tokens."""


@dataclass
class Prepared:
    prompt: str
    input_ids: list[int]
    input_tokens: int
    dropped_oldest_pairs: int
    prompt_sha256: str
    messages: list[dict] = field(repr=False)


def render_chat(tokenizer: Any, messages: list[dict]) -> str:
    try:
        rendered = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True, enable_thinking=False
        )
    except TypeError:
        rendered = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    if not isinstance(rendered, str):
        raise TypeError(f"Chat template returned {type(rendered).__name__}, expected str")
    return rendered


def validate_history(history: list[dict]) -> None:
    if len(history) % 2:
        raise ValueError("History must contain complete user/assistant pairs")
    for i, m in enumerate(history):
        expected = "user" if i % 2 == 0 else "assistant"
        if set(m) != {"role", "content"} or m["role"] != expected or not isinstance(m["content"], str):
            raise ValueError(f"Malformed history message at index {i}")


def build_prompt(tokenizer: Any, system: str, history: list[dict], user: str, max_input_tokens: int) -> Prepared:
    """Render the prompt; drop the oldest complete pairs until it fits.

    Raises InputBudgetError when even the system prompt plus the current user
    turn exceed max_input_tokens.
    """
    validate_history(history)
    kept = list(history)
    dropped = 0
    while True:
        messages = [{"role": "system", "content": system}, *kept, {"role": "user", "content": user}]
        prompt = render_chat(tokenizer, messages)
        ids = tokenizer(prompt, add_special_tokens=False)["input_ids"]
        if len(ids) <= max_input_tokens:
            return Prepared(
                prompt=prompt,
                input_ids=list(ids),
                input_tokens=len(ids),
                dropped_oldest_pairs=dropped,
                prompt_sha256=hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
                messages=messages,
            )
        if len(kept) < 2:
            raise InputBudgetError(
                f"Current turn needs {len(ids)} tokens; the input limit is {max_input_tokens} tokens"
            )
        kept = kept[2:]
        dropped += 1


def reached_limit(new_ids: list[int], max_new_tokens: int, eos_ids: set[int]) -> bool:
    """True only when generation stopped because of the token budget.

    The research runtimes use len(new) >= max_new_tokens, which also flags an
    answer that ends with EOS exactly at the limit (EC-29).
    """
    if len(new_ids) < max_new_tokens:
        return False
    return not (new_ids and new_ids[-1] in eos_ids)


def _eos_ids(generation_config: Any, tokenizer: Any) -> set[int]:
    ids: set[int] = set()
    value = getattr(generation_config, "eos_token_id", None)
    if isinstance(value, int):
        ids.add(value)
    elif isinstance(value, (list, tuple)):
        ids.update(int(v) for v in value)
    if tokenizer.eos_token_id is not None:
        ids.add(int(tokenizer.eos_token_id))
    return ids


class LocalHFBackend:
    """Loads the pinned model once and serves greedy generations."""

    def __init__(self, cfg: DemoConfig):
        # Must be set before torch / transformers are imported.
        os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
        os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
        import torch
        import transformers
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.cfg = cfg
        self.torch = torch
        self.snapshot: Path = check_snapshot(cfg.hf_cache, cfg.model_id, cfg.model_revision)
        self.device = self._pick_device(cfg.device)
        dtype = {"bfloat16": torch.bfloat16, "float16": torch.float16, "float32": torch.float32}[cfg.dtype]
        if self.device == "cpu" and dtype != torch.float32:
            dtype = torch.float32  # reduced precision on CPU is slow and poorly supported

        torch.manual_seed(cfg.seed)
        t0 = time.monotonic()
        kw = dict(local_files_only=True, trust_remote_code=False)
        self.tokenizer = AutoTokenizer.from_pretrained(str(self.snapshot), **kw)
        if not getattr(self.tokenizer, "chat_template", None):
            raise RuntimeError("Tokenizer has no chat template")
        self.model = AutoModelForCausalLM.from_pretrained(str(self.snapshot), dtype=dtype, **kw)
        self.model.to(self.device)
        self.model.eval()
        self.model.requires_grad_(False)
        self.load_seconds = round(time.monotonic() - t0, 2)

        self.eos_ids = _eos_ids(self.model.generation_config, self.tokenizer)
        if self.tokenizer.eos_token_id is None:
            raise RuntimeError("Tokenizer has no EOS token")
        self.special_tokens = set(self.tokenizer.all_special_tokens) | set(CONTROL_TOKENS)
        self.decode_args = dict(
            do_sample=False,
            max_new_tokens=cfg.max_new_tokens,
            use_cache=True,
            num_beams=1,
            pad_token_id=self.tokenizer.eos_token_id,
        )
        # One model on the GPU at a time; shared with on-device speech-to-text (transcribe.py).
        self.gpu_lock = threading.Lock()
        self.info = {
            "model_id": cfg.model_id,
            "model_revision": cfg.model_revision,
            "snapshot": str(self.snapshot),
            "device": self.device,
            "dtype": str(dtype).replace("torch.", ""),
            "torch": torch.__version__,
            "transformers": transformers.__version__,
            "load_seconds": self.load_seconds,
            "generation_config": self.model.generation_config.to_dict(),
            "decode_args": self.decode_args,
            "eos_ids": sorted(self.eos_ids),
            "max_input_tokens": cfg.max_input_tokens,
        }

    def _pick_device(self, requested: str) -> str:
        torch = self.torch
        if requested == "auto":
            if torch.backends.mps.is_available():
                return "mps"
            if torch.cuda.is_available():
                return "cuda"
            return "cpu"
        if requested == "mps" and not torch.backends.mps.is_available():
            raise RuntimeError("MPS requested but not available")
        if requested == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("CUDA requested but not available")
        return requested

    def _sync(self) -> None:
        if self.device == "mps":
            self.torch.mps.synchronize()
        elif self.device == "cuda":
            self.torch.cuda.synchronize()

    def prepare(self, system: str, history: list[dict], user: str) -> Prepared:
        return build_prompt(self.tokenizer, system, history, user, self.cfg.max_input_tokens)

    def _inputs(self, prepared: Prepared) -> tuple[Any, Any]:
        torch = self.torch
        input_ids = torch.tensor([prepared.input_ids], dtype=torch.long, device=self.device)
        return input_ids, torch.ones_like(input_ids)

    def _decode_args(self, max_new_tokens: int | None) -> dict:
        args = dict(self.decode_args)
        if max_new_tokens is not None:
            if int(max_new_tokens) < 1:
                raise ValueError("max_new_tokens must be >= 1")
            args["max_new_tokens"] = int(max_new_tokens)
        return args

    def _avoid_args(self, prepared: Prepared, avoid: list[str] | None) -> dict:
        """Repeat guard (2026-12-07 UTC): a logits processor that bans the token which would complete an
        n-gram (REPEAT_NGRAM_TOKENS) of one of the `avoid` texts inside the newly generated tokens. Greedy
        decoding then takes the next most likely token, so long word-for-word copies of earlier answers
        cannot be generated; shorter shared phrases are still possible."""
        if not avoid:
            return {}
        from transformers import LogitsProcessor, LogitsProcessorList

        n = REPEAT_NGRAM_TOKENS
        tok = self.tokenizer
        seqs = [tok(t, add_special_tokens=False)["input_ids"] for t in avoid if t]
        table = ngram_table(seqs, n)
        start = prepared.input_tokens
        # A banned word is also banned with or without its leading space: otherwise greedy decoding can
        # pick the other spelling and glue it to the previous word ("can take" -> "cantake", dev run r2).
        spellings: dict[int, set[int]] = {}
        for banned in table.values():
            for t in list(banned):
                if t not in spellings:
                    word = tok.decode([t]).strip()
                    found = {t}
                    for variant in (word, " " + word) if word else ():
                        ids = tok(variant, add_special_tokens=False)["input_ids"]
                        if len(ids) == 1:
                            found.add(ids[0])
                    spellings[t] = found
                banned |= spellings[t]

        class _BlockRepeats(LogitsProcessor):
            def __call__(self, input_ids: Any, scores: Any) -> Any:
                if input_ids.shape[1] - start >= n - 1:
                    banned = table.get(tuple(input_ids[0, 1 - n :].tolist()))
                    if banned:
                        scores[:, list(banned)] = -float("inf")
                return scores

        return {"logits_processor": LogitsProcessorList([_BlockRepeats()])}

    def _result(self, prepared: Prepared, out: Any, max_new: int, elapsed: float, cancelled: bool) -> dict:
        if out.shape[0] != 1 or out[0, : prepared.input_tokens].tolist() != prepared.input_ids:
            raise RuntimeError("Generated sequence does not start with the prompt")
        new_ids = out[0, prepared.input_tokens :].tolist()
        return {
            "raw": self.tokenizer.decode(new_ids, skip_special_tokens=True).strip(),
            "generated_tokens": len(new_ids),
            "generation_reached_limit": (not cancelled) and reached_limit(new_ids, max_new, self.eos_ids),
            "cancelled": cancelled,
            "elapsed_seconds": round(elapsed, 3),
        }

    def generate(self, prepared: Prepared, max_new_tokens: int | None = None, avoid: list[str] | None = None) -> dict:
        args = self._decode_args(max_new_tokens) | self._avoid_args(prepared, avoid)
        input_ids, attention = self._inputs(prepared)
        with self.gpu_lock:
            self._sync()
            t0 = time.monotonic()
            with self.torch.inference_mode():
                out = self.model.generate(input_ids=input_ids, attention_mask=attention, **args)
            self._sync()
            elapsed = time.monotonic() - t0
        return self._result(prepared, out, args["max_new_tokens"], elapsed, cancelled=False)

    def stream(
        self,
        prepared: Prepared,
        on_text: Callable[[str], None],
        cancel: threading.Event | None = None,
        max_new_tokens: int | None = None,
        avoid: list[str] | None = None,
    ) -> dict:
        """Generate like `generate`, calling `on_text` with each new text fragment.

        - `cancel.set()` (for example, the user interrupts) stops generation
          before the next token; the result then has `cancelled=True` and the
          text generated so far.
        - If `on_text` raises, generation is stopped and the error re-raised.
        - Errors inside the generation thread are re-raised here.
        - The final `raw` text is decoded from the token ids, exactly as in
          `generate`, so streamed and non-streamed answers are identical.
        """
        from transformers import StoppingCriteria, StoppingCriteriaList, TextIteratorStreamer

        torch = self.torch
        args = self._decode_args(max_new_tokens) | self._avoid_args(prepared, avoid)
        input_ids, attention = self._inputs(prepared)
        stop = threading.Event()

        class _Stop(StoppingCriteria):
            def __call__(self, ids: Any, scores: Any, **kwargs: Any) -> Any:
                flag = stop.is_set() or (cancel is not None and cancel.is_set())
                return torch.full((ids.shape[0],), flag, dtype=torch.bool, device=ids.device)

        streamer = TextIteratorStreamer(
            self.tokenizer, skip_prompt=True, skip_special_tokens=True, timeout=STREAM_TIMEOUT_SECONDS
        )
        box: dict[str, Any] = {}

        def work() -> None:
            try:
                with torch.inference_mode():
                    box["out"] = self.model.generate(
                        input_ids=input_ids,
                        attention_mask=attention,
                        streamer=streamer,
                        stopping_criteria=StoppingCriteriaList([_Stop()]),
                        **args,
                    )
            except BaseException as exc:  # noqa: BLE001 - re-raised in the caller thread
                box["error"] = exc
                streamer.end()  # release the consumer loop

        consumer_error: BaseException | None = None
        first_text_seconds: float | None = None
        with self.gpu_lock:
            self._sync()
            t0 = time.monotonic()
            worker = threading.Thread(target=work, name="avatar-generate", daemon=True)
            worker.start()
            try:
                for fragment in streamer:
                    if not fragment or stop.is_set():
                        continue
                    if first_text_seconds is None:
                        first_text_seconds = time.monotonic() - t0
                    try:
                        on_text(fragment)
                    except BaseException as exc:  # noqa: BLE001 - stop generation, keep draining
                        consumer_error = exc
                        stop.set()
            except queue.Empty:
                stop.set()
                box.setdefault(
                    "error", TimeoutError(f"No generated text for {STREAM_TIMEOUT_SECONDS:.0f} s; generation stopped")
                )
            finally:
                worker.join(timeout=STREAM_TIMEOUT_SECONDS)
            if worker.is_alive():
                stop.set()
                raise RuntimeError("Generation thread did not stop; restart the backend")
            self._sync()
            elapsed = time.monotonic() - t0
        if consumer_error is not None:
            raise consumer_error
        if "error" in box:
            raise box["error"]
        cancelled = cancel is not None and cancel.is_set()
        result = self._result(prepared, box["out"], args["max_new_tokens"], elapsed, cancelled)
        result["first_text_seconds"] = None if first_text_seconds is None else round(first_text_seconds, 3)
        return result
