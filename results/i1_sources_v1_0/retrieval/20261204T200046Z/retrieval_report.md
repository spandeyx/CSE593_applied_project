# I-1 retrieval evaluation

Protocol v1.0 (`09f5c6ab00d5`), gold set `f351fbdd3bcc`, commit `8d35fb5e83`, clean: True.

## Means over the 40 questions

| Config | hit4 | hit_given | mrr10 | recall20 | ndcg10 | chars given |
|---|---|---|---|---|---|---|
| R0 frozen | 0.275 | 0.300 | 0.212 | 0.353 | 0.192 | 1233 |
| R1 window_bm25 | 0.425 | 0.575 | 0.256 | 0.540 | 0.270 | 2037 |
| R2 hybrid_lexical | 0.375 | 0.475 | 0.299 | 0.543 | 0.284 | 2071 |
| R3 hybrid | 0.475 | 0.600 | 0.293 | 0.555 | 0.310 | 2258 |
| R4 hybrid_rewrite | 0.500 | 0.625 | 0.309 | 0.568 | 0.322 | 2305 |

## Primary test: Hit@4, R4 against R0

R0 0.275, R4 0.500, difference +0.225 (bootstrap 95% [+0.075, +0.375]); wins/ties/losses 10/29/1; p = 0.01172 (exact (equal-size differences, binomial)).

## Secondary tests (Holm-adjusted)

| Measure | R0 | R4 | Difference | 95% interval | W/T/L | p | p (Holm) |
|---|---|---|---|---|---|---|---|
| hit_given | 0.300 | 0.625 | +0.325 | [+0.175, +0.475] | 13/27/0 | 0.0002441 | 0.0009766 |
| mrr10 | 0.212 | 0.309 | +0.096 | [-0.019, +0.215] | 19/16/5 | 0.1203 | 0.1203 |
| recall20 | 0.353 | 0.568 | +0.215 | [+0.096, +0.342] | 11/28/1 | 0.001953 | 0.005859 |
| ndcg10 | 0.192 | 0.322 | +0.129 | [+0.039, +0.225] | 20/14/6 | 0.00924 | 0.01848 |

## By kind (descriptive)

| Config | Kind | hit4 | hit_given | mrr10 | recall20 | ndcg10 |
|---|---|---|---|---|---|---|
| R0 | famous | 0.333 | 0.400 | 0.272 | 0.537 | 0.281 |
| R0 | paraphrase | 0.200 | 0.200 | 0.161 | 0.200 | 0.109 |
| R0 | follow_up | 0.300 | 0.300 | 0.200 | 0.308 | 0.184 |
| R1 | famous | 0.533 | 0.600 | 0.406 | 0.694 | 0.387 |
| R1 | paraphrase | 0.267 | 0.467 | 0.082 | 0.333 | 0.115 |
| R1 | follow_up | 0.500 | 0.700 | 0.292 | 0.617 | 0.327 |
| R2 | famous | 0.533 | 0.600 | 0.356 | 0.626 | 0.375 |
| R2 | paraphrase | 0.267 | 0.267 | 0.231 | 0.400 | 0.164 |
| R2 | follow_up | 0.300 | 0.600 | 0.317 | 0.633 | 0.327 |
| R3 | famous | 0.533 | 0.667 | 0.454 | 0.692 | 0.430 |
| R3 | paraphrase | 0.467 | 0.467 | 0.136 | 0.367 | 0.173 |
| R3 | follow_up | 0.400 | 0.700 | 0.287 | 0.633 | 0.336 |
| R4 | famous | 0.533 | 0.667 | 0.454 | 0.692 | 0.430 |
| R4 | paraphrase | 0.467 | 0.467 | 0.136 | 0.367 | 0.173 |
| R4 | follow_up | 0.500 | 0.800 | 0.350 | 0.683 | 0.383 |

## Per question: Hit@4 and Hit@given

| Item | Kind | R0 | R1 | R2 | R3 | R4 |
|---|---|---|---|---|---|---|
| R01 | famous | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| R02 | famous | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| R03 | famous | 0/0 | 1/1 | 0/1 | 0/1 | 0/1 |
| R04 | famous | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| R05 | famous | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| R06 | famous | 0/0 | 1/1 | 1/1 | 1/1 | 1/1 |
| R07 | famous | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| R08 | famous | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| R09 | famous | 1/1 | 0/1 | 1/1 | 1/1 | 1/1 |
| R10 | famous | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| R11 | famous | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| R12 | famous | 0/0 | 1/1 | 1/1 | 1/1 | 1/1 |
| R13 | famous | 0/0 | 1/1 | 1/1 | 1/1 | 1/1 |
| R14 | famous | 0/1 | 0/0 | 0/0 | 0/1 | 0/1 |
| R15 | famous | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| R16 | paraphrase | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| R17 | paraphrase | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| R18 | paraphrase | 0/0 | 1/1 | 0/0 | 0/0 | 0/0 |
| R19 | paraphrase | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| R20 | paraphrase | 0/0 | 0/1 | 0/0 | 1/1 | 1/1 |
| R21 | paraphrase | 0/0 | 0/0 | 0/0 | 1/1 | 1/1 |
| R22 | paraphrase | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| R23 | paraphrase | 0/0 | 1/1 | 1/1 | 1/1 | 1/1 |
| R24 | paraphrase | 1/1 | 0/1 | 1/1 | 1/1 | 1/1 |
| R25 | paraphrase | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| R26 | paraphrase | 0/0 | 1/1 | 0/0 | 1/1 | 1/1 |
| R27 | paraphrase | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| R28 | paraphrase | 1/1 | 0/1 | 1/1 | 1/1 | 1/1 |
| R29 | paraphrase | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| R30 | paraphrase | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| R31 | follow_up | 0/0 | 1/1 | 0/0 | 1/1 | 1/1 |
| R32 | follow_up | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| R33 | follow_up | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| R34 | follow_up | 0/0 | 1/1 | 0/0 | 0/0 | 1/1 |
| R35 | follow_up | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| R36 | follow_up | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| R37 | follow_up | 0/0 | 1/1 | 1/1 | 1/1 | 1/1 |
| R38 | follow_up | 0/0 | 0/1 | 0/1 | 0/1 | 0/1 |
| R39 | follow_up | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| R40 | follow_up | 0/0 | 0/0 | 0/1 | 0/1 | 0/1 |

## Rewrites (R4)

- R31: "And how does his family feel about that?" -> "How does Euthyphro's family feel about him taking his own father to court in Plato's *Euthyphro*?"
- R32: "What does he think it means?" -> "What does Socrates think the dream he describes to Crito in his prison cell means?"
- R33: "Why was he not punished for refusing?" -> "Why was Socrates not punished for refusing to arrest Leon of Salamis when the Thirty ordered him to do so?"
- R34: "How did that ruler get to the throne?" -> "How did the ruler who seized power through crimes get to the throne in Plato's dialogues?"
- R35: "What does Socrates warn him about on the way?" -> "What does Socrates warn Hippocrates about on the way?"
- R36: "Did the other great statesmen do any better with their sons?" -> "Did any other great statesmen in ancient Athens do a better job of raising their sons than Themistocles did?"
- R38: "Why does he say the head cannot be treated on its own?" -> "Why does Socrates argue that the head cannot be treated on its own in the context of Charmides' headache?"
- R39: "So what are they happy to let him do?" -> "In the Lysis, what activities are the boy's parents happy to let him engage in instead of driving the chariot?"
- R40: "Does Callicles accept the comparison?" -> "Does Callicles accept the comparison of the leaky jars that Socrates offers?"
