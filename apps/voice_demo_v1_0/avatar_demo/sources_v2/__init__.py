"""Sources mode v2 (improvement I-1): better passages in, checked sentences out.

Sources mode v1 is the S1 system of the S0-S4 comparison (grounded.py): BM25 over single speaker
turns, the frozen response policy and mechanical checks. Its known failures are: famous passages not
found, cited passages without their context ("BOY: Yes."), questions by Socrates read as his
assertions, and sentences whose citation does not support them. Sources mode v2 keeps the frozen
turn loop (`integration_v1_1.run_turn`: attempts, retry, fallbacks, history rule) and replaces four
parts of it:

1. retrieval (`retrieval.py`): each turn is also indexed with its neighbours (`windows.py`); BM25
   over turns and windows and a small dense embedder (`dense.py`) are fused with reciprocal rank
   fusion (`fusion.py`); a follow-up question is rewritten as a standalone question (`rewrite.py`);
2. evidence (`evidence.py`): each primary passage comes with the turns around it, so a reply is
   given with the question it answers;
3. dialogue acts (`tags.py`): each evidence row says whether the turn asks, asserts, assents or
   denies, so a question is not read as an assertion;
4. checks (`support.py`): after the demo's corrected mechanical checks, each cited sentence is
   checked against its passages by a small entailment model; unsupported sentences are removed or
   the draft is rejected.

The evaluation protocol is `experiments/i1_sources/v1_0/i1_sources_v1_0/PROTOCOL_v1_0.md`. Sources
mode v1 is not changed: the demo and the I-3 suite system `demo_v1_0` still run it.
"""

VERSION = "SOURCES_V2_V1_0"
