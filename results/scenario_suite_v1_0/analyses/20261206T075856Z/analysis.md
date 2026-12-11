# Scenario suite v1.0: before/after analysis

- before: `demo_v1_0__20261204T020909Z__before1` (demo_v1_0), fingerprint `3c182087426f53ab`
- after: `after_v1_0__20261206T002225Z__after1` (after_v1_0), fingerprint `c9298ba9ad486e9b`
- Determinism (before run repeated): same fingerprint True, identical transcripts True, differing turns 0

## Primary measure

**Share of primary checks passed per conversation** (n = 12)

- Mean before 0.634, after 0.575, difference -0.059 (95% bootstrap CI -0.180 to 0.056), d_z -0.27
- Wins/ties/losses 2/7/3; sign-flip p = 0.5000; sign test p = 1.0000

## Secondary measures (Holm-adjusted within this family)

**auto_score** (n = 12)

- Mean before 0.665, after 0.635, difference -0.031 (95% bootstrap CI -0.086 to 0.014), d_z -0.32
- Wins/ties/losses 1/9/2; sign-flip p = 0.5000; sign test p = 1.0000
- Holm-adjusted p: 1.0000

**one_question_rate** (n = 10; left out: S08, S09)

- Mean before 0.748, after 0.786, difference 0.038 (95% bootstrap CI -0.087 to 0.150), d_z 0.19
- Wins/ties/losses 3/6/1; sign-flip p = 0.6250; sign test p = 0.6250
- Holm-adjusted p: 1.0000

**mean_words** (n = 10; left out: S08, S09)

- Mean before 73.885, after 72.390, difference -1.495 (95% bootstrap CI -31.117 to 22.046), d_z -0.03
- Wins/ties/losses 6/0/4; sign-flip p = 0.8496; sign test p = 0.7539
- Holm-adjusted p: 1.0000

## By mode (descriptive)

| Mode | Measure | Before | After |
|---|---|---|---|
| conversation | primary_score | 0.714 | 0.702 |
| conversation | auto_score | 0.690 | 0.702 |
| sources | primary_score | 0.521 | 0.397 |
| sources | auto_score | 0.630 | 0.540 |

## Single-turn controls (descriptive)

| Control | Before | After |
|---|---|---|
| K01 | 1.000 | 0.000 |
| K02 | 1.000 | 1.000 |
| K03 | 0.333 | 0.333 |

Proxy checks agree with the reviewer on 19/20 (kappa 0.898).

## Per scenario

| Scenario | Before primary | After primary | Before auto | After auto |
|---|---|---|---|---|
| C01 | 0.500 | 0.500 | 1/2 | 1/2 |
| C02 | 0.500 | 0.500 | 1/2 | 1/2 |
| C03 | 0.500 | 0.500 | 0/1 | 0/1 |
| C04 | 0.667 | 1.000 | 2/2 | 2/2 |
| C05 | 1.000 | 0.500 | 1/1 | 1/1 |
| C06 | 1.000 | 1.000 | 2/2 | 2/2 |
| C12 | 0.833 | 0.917 | 10/12 | 11/12 |
| S07 | 0.500 | 0.500 | 3/4 | 3/4 |
| S08 | 0.571 | 0.286 | 3/4 | 2/4 |
| S09 | 0.333 | 0.333 | 2/5 | 2/5 |
| S10 | 1.000 | 0.667 | 5/5 | 4/5 |
| S11 | 0.200 | 0.200 | 1/4 | 1/4 |
| K01 | 1.000 | 0.000 | 1/1 | 1/1 |
| K02 | 1.000 | 1.000 | 1/1 | 1/1 |
| K03 | 0.333 | 0.333 | 1/3 | 1/3 |
