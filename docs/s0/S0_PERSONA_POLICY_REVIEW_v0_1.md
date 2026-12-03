# S0 v0.1 — Persona-prompt review checkpoint

**Status:** `PENDING_EXACT_POLICY_REVIEW`.

The existing repository policy is expected at `docs/persona/persona_policy_v0.2.md`.
That document was **not accessible in the materials provided to the author of this package**. The initial `configs/s0/s0_system_prompt_v0_1.txt` was drafted strictly from the approved *AI Avatar: A Source-Grounded Socratic Dialogue System* proposal, especially sections 1, 2, 3.2, and 7, and is **not represented as an exact implementation of persona_policy_v0.2.md**.

Before calling S0 a formal reproducible research baseline:

1. Inspect the full existing `docs/persona/persona_policy_v0.2.md`.
2. Confirm the prompt follows all material policy rules and does not invent a different Socratic persona.
3. If a change is necessary, use a **new prompt version** and record its SHA-256; never edit existing frozen P1A contracts or policy.
4. Record the reviewer, date, decision, policy SHA-256, prompt SHA-256, and any discrepancy resolution in this checkpoint. Do not fill or imply an approval before it happens.
5. Confirm that no retrieval, DAPT, or SFT is enabled in the S0 model/configuration.

Run `python3 src/inference/s0_cli_v0_1.py preflight --repo-root .` to see both content hashes and the existing persona-policy headings. Preflight does not load a model.

This checkpoint concerns only the **new S0 operational system prompt**. It does **not** reopen the completed philosophical definitions, facet approvals, global semantic policy, or twelve contract freezes.
