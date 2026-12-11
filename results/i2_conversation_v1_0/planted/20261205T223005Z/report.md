# I-2 commitment record on the planted dialogues

Commit `98cf96ef2756`, clean: True. Planted file `532e16b73711`; protocol `3ec7e4ca5254`.

| Measure | Value (Wilson 95%) |
|---|---|
| Precision | 24/24 = 1.0 [0.862, 1.0] |
| Recall | 24/36 = 0.6667 [0.5033, 0.7979] |
| Kind correct (matched items) | 23/24 = 0.9583 [0.7976, 0.9926] |
| Hedges kept as hypothetical | 3/3 = 1.0 [0.4385, 1.0] |
| Other items recorded as hypothetical | 0/21 = 0.0 [0.0, 0.1546] |
| Attribution errors (decoys recorded as agreed) | 1 |
| Grounding rate (proposed items that passed the checks) | 25/35 = 0.7143 [0.5495, 0.8367] |
| Withdrawals found | 2/3 = 0.6667 [0.2077, 0.9385]; false 0 |

Drop reasons: {"no_clear_agreement": 10}

Tensions: 4 planted; NLI threshold 0.9.

| Rule | Planted found | False | Arguable raised |
|---|---|---|---|
| runtime | 3 (D1 g5 g1, D4 g3 g1, D8 g3 g1) | 2 | 2 |
| nli_0.5 | 3 (D1 g5 g1, D4 g3 g1, D8 g3 g1) | 2 | 3 |
| model | 0 (none) | 0 | 0 |
| both | 0 (none) | 0 | 0 |

**Decision (section 6):** record feeds the reply prompt: **False** ({"precision": true, "attribution_errors": true, "false_tensions": false}).

By turn position (planted required / recorded / matched):

| Turn | Planted | Recorded | Matched |
|---|---|---|---|
| 1 | 8 | 7 | 7 |
| 2 | 8 | 3 | 3 |
| 3 | 6 | 4 | 4 |
| 4 | 9 | 6 | 6 |
| 5 | 4 | 3 | 3 |
| 6 | 1 | 1 | 1 |

Extraction: 42 calls, 0 parse failures, 0 token-limit hits, mean 4.59 s (max 8.341), mean 53.9 tokens.

Moves chosen on the scripted user turns (descriptive): {"PROBE_REASON": 15, "SECURE_PREMISE": 5, "DRAW_IMPLICATION": 4, "CHECK_SINCERITY": 6, "TEST_COUNTEREXAMPLE": 4, "RAISE_TENSION": 4, "ANSWER_REQUEST": 1, "ASK_DEFINITION": 1, "SUMMARISE_AND_CHECK": 1, "CLOSE_IN_APORIA": 1}

## Recorded items with no planted match (for reading)

(none)

## Planted items not recorded

- D1 t2 g2 ['thesis']: 'Giving it back would be wrong'
- D2 t2 g2 ['thesis']: 'they are still my friend'
- D2 t4 g3 ['thesis', 'definition']: 'they all involve trust'
- D2 t4 g4 ['thesis']: "usefulness isn't what makes someone a friend"
- D3 t3 g3 ['thesis']: "An act can't be both"
- D4 t2 g2 ['thesis']: "Guessing isn't knowing"
- D5 t1 g2 ['thesis']: 'the more pleasure a life has, the happier it is'
- D5 t2 g3 ['hypothetical']: 'I suppose they are'
- D5 t3 g4 ['thesis']: 'It sounds like a poor life'
- D7 t2 g3 ['thesis']: 'Parents are not always good teachers'
- D7 t4 g5 ['thesis']: 'they disagree all the time'
- D7 t5 g6 ['hypothetical']: 'Probably not'

## Tension pairs

| Dialogue | Recorded pair | Planted pair | NLI | Model listed | Planted | Arguable |
|---|---|---|---|---|---|---|
| D1 | c2-c1 | ['g3', 'g1'] | 0.0074 | False | False | True |
| D1 | c4-c1 | ['g5', 'g1'] | 0.9986 | False | True | False |
| D1 | c4-c2 | ['g5', 'g3'] | 0.9737 | False | False | False |
| D2 | c2-c1 | ['g5', 'g1'] | 0.0809 | False | False | False |
| D3 | c3-c1 | ['g4', 'g1'] | 0.9977 | False | False | True |
| D4 | c2-c1 | ['g3', 'g1'] | 0.9975 | False | True | False |
| D4 | c3-c2 | ['g4', 'g3'] | 0.0014 | False | False | False |
| D4 | c4-c2 | ['g5', 'g3'] | 0.0007 | False | False | False |
| D4 | c4-c3 | ['g5', 'g4'] | 0.0014 | False | False | False |
| D5 | c2-c1 | ['g5', 'g1'] | 0.992 | False | False | True |
| D6 | c2-c1 | ['g2', 'g1'] | 0.0697 | False | False | True |
| D6 | c3-c1 | ['g3', 'g1'] | 0.0013 | False | False | True |
| D6 | c3-c2 | ['g3', 'g2'] | 0.9708 | False | False | False |
| D8 | c2-c1 | ['g2', 'g1'] | 0.0496 | False | False | True |
| D8 | c3-c1 | ['g3', 'g1'] | 0.9385 | False | True | False |
| D8 | c3-c2 | ['g3', 'g2'] | 0.0003 | False | False | False |
| D8 | c4-c1 | ['g4', 'g1'] | 0.7418 | False | False | True |
| D8 | c4-c2 | ['g4', 'g2'] | 0.003 | False | False | False |
| D8 | c4-c3 | ['g4', 'g3'] | 0.0042 | False | False | False |
