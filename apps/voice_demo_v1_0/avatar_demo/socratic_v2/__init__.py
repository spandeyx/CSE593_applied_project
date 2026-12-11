"""Conversation mode v2 (improvement I-2): a move chosen by rule and a record of the user's commitments.

Conversation mode v1 is the S0 persona prompt with the voice rules (conversation.py): the model alone
decides what to do in each turn. Its known failures are several questions per turn, lost
concessions, and positions attributed to the user that the user never took. Conversation mode v2
keeps the S0 prompt, the voice rules and the model unchanged, and adds two parts around them:

1. a move selector (`moves.py`): fixed rules choose one Socratic move per turn from the user's words
   (`features.py`) and the record below; a one-line instruction for the move, with the one-question
   rule, is added to the latest user message in the prompt of that turn only;
2. a commitment record (`commitments.py`, `extract.py`, `tensions.py`): after each answer, a separate
   model call lists what the user committed to in that turn; Python keeps an item only when its quote
   is the user's own words, verbatim; two commitments are put to the user as a possible tension when
   an entailment model finds them in conflict, always as a question.

`controller.py` joins the parts for one conversation. The extraction runs after the answer, so it is
not on the path to the spoken reply; the next turn waits for it, so every turn sees the record of
all earlier turns and runs are reproducible.

The design follows the research report (reports/Socratic partner improvement research.md, I-2). The
evaluation protocol is `experiments/i2_conversation/v1_0/i2_conversation_v1_0/PROTOCOL_v1_0.md`.
Conversation mode v1 is not changed: without a controller, `Conversation` runs exactly as before.
"""

VERSION = "SOCRATIC_V2_V1_0"
