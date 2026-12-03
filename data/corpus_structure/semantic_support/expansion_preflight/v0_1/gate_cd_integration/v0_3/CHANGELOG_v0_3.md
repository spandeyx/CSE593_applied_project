# Gate D v0.3 source/model bridge: targeted delta

**Parent implementation:** `v0_2/source_model_bridge_v0_2.py` SHA-256
`3febbe8572ec3c28580a2e29a6f9288d84d8aea2e54a0cc03be13eb5c111a5b1`

- Added `source_exact_quote_options`: unranked, exactly matched, unique contiguous
  substrings of canonical TARGET (up to 18), including source line breaks.
- Added strict JSON newline-escape instruction; the model must choose evidence
  based on material facet support, not merely copy convenient text.
- The required response JSON schema and deterministic decision functions remain
  unchanged; unsupported/rejected evidence is never autocorrected.
- Added `prompt-selftest`, without reopening previous broad regression suites.
- Added v0.3 prompt-version metadata to output traces.
- Added read-only consolidation audit that fails closed and never authorizes freeze.

**Compatibility constraint:** Existing v0.1 and v0.2 bridges, all four frozen
contracts, eight candidate JSONs, approved worksheets, frozen global policy,
canonical batches and historical Qwen model revision remain untouched.

**New experiments are DEVELOPMENT ONLY.** No passage-level accuracy claims.
