# I-1 support checker evaluation

Reference labels: **chatgpt_all** (kappa 0.637 > 0.6).

## Agreement on the student subset

40 items. Cohen's kappa, three categories: 0.637 (raw agreement 0.825, chance 0.518). Four labels: 0.660 (raw agreement 0.775).

| Student \ ChatGPT | SUPPORTED | UNSUPPORTED | NOT_A_CLAIM |
|---|---|---|---|
| SUPPORTED | 12 | 6 | 0 |
| UNSUPPORTED | 1 | 21 | 0 |
| NOT_A_CLAIM | 0 | 0 | 0 |

## Labels: chatgpt_all (reference)

Natural items: 97 (51 unsupported); constructed: 22. Threshold 0.5.

| Checker | BAcc | Unsupported recall (95%) | Unsupported precision (95%) | Confusion (TP/FN/TN/FP) |
|---|---|---|---|---|
| accept_all | 0.500 | 0.000 [0.00, 0.07] | n/a | 0/51/46/0 |
| lexical_overlap | 0.595 | 0.647 [0.51, 0.76] | 0.611 [0.48, 0.73] | 33/18/25/21 |
| minicheck | 0.668 | 0.706 [0.57, 0.81] | 0.679 [0.55, 0.79] | 36/15/29/17 |
| factcg | 0.690 | 0.706 [0.57, 0.81] | 0.706 [0.57, 0.81] | 36/15/31/15 |
| nli | 0.683 | 0.431 [0.31, 0.57] | 0.880 [0.70, 0.96] | 22/29/43/3 |

Constructed hard negatives, flagged / n:

| Checker | speaker_swap | negation | reversed_comparison | overstated_conclusion |
|---|---|---|---|---|
| accept_all | 0/6 | 0/6 | 0/4 | 0/6 |
| lexical_overlap | 2/6 | 1/6 | 1/4 | 3/6 |
| minicheck | 3/6 | 5/6 | 4/4 | 5/6 |
| factcg | 6/6 | 6/6 | 3/4 | 6/6 |
| nli | 3/6 | 6/6 | 3/4 | 5/6 |

## Labels: student_subset (reported beside the reference)

Natural items: 32 (14 unsupported); constructed: 8. Threshold 0.5.

| Checker | BAcc | Unsupported recall (95%) | Unsupported precision (95%) | Confusion (TP/FN/TN/FP) |
|---|---|---|---|---|
| accept_all | 0.500 | 0.000 [0.00, 0.22] | n/a | 0/14/18/0 |
| lexical_overlap | 0.460 | 0.643 [0.39, 0.84] | 0.409 [0.23, 0.61] | 9/5/5/13 |
| minicheck | 0.679 | 0.857 [0.60, 0.96] | 0.571 [0.37, 0.76] | 12/2/9/9 |
| factcg | 0.679 | 0.857 [0.60, 0.96] | 0.571 [0.37, 0.76] | 12/2/9/9 |
| nli | 0.694 | 0.500 [0.27, 0.73] | 0.778 [0.45, 0.94] | 7/7/16/2 |

Constructed hard negatives, flagged / n:

| Checker | speaker_swap | negation | reversed_comparison | overstated_conclusion |
|---|---|---|---|---|
| accept_all | 0/2 | 0/2 | 0/2 | 0/2 |
| lexical_overlap | 1/2 | 0/2 | 0/2 | 2/2 |
| minicheck | 1/2 | 1/2 | 2/2 | 1/2 |
| factcg | 2/2 | 2/2 | 1/2 | 2/2 |
| nli | 1/2 | 2/2 | 1/2 | 1/2 |

**Runtime checker:** factcg (highest balanced accuracy, on the reference labels).

## Speed (CPU, seconds per answer)

| Checker | Answers | Cold | Warm median | Warm p95 |
|---|---|---|---|---|
| minicheck | 52 | 0.896 | 0.346 | 1.007 |
| factcg | 52 | 0.788 | 0.381 | 1.006 |
