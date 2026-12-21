# Main experiment (main-1)

Each count refers to one model and condition.

## Correct by group (A / B / C / C+check)

| group | n | opus | haiku | luna | gemini |
| --- | --- | --- | --- | --- | --- |
| ambiguous | 14 | 0 / 7 / 6 / 6 | 3 / 8 / 8 / 8 | 8 / 12 / 12 / 12 | 2 / 7 / 3 / 3 |
| direct | 36 | 0 / 25 / 32 / 35 | 0 / 15 / 26 / 32 | 4 / 34 / 36 / 36 | 2 / 35 / 31 / 34 |
| free | 36 | 0 / 18 / 29 / 29 | 0 / 15 / 24 / 25 | 1 / 34 / 36 / 36 | 1 / 23 / 26 / 28 |
| unanswerable | 14 | 5 / 4 / 3 / 3 | 9 / 6 / 8 / 8 | 12 / 14 / 11 / 11 | 6 / 4 / 6 / 6 |

## Correct by type (B / C)

| type | n | opus | haiku | luna | gemini |
| --- | --- | --- | --- | --- | --- |
| cash | 10 | 6 / 7 | 7 / 7 | 9 / 10 | 8 / 5 |
| combo | 11 | 7 / 8 | 3 / 5 | 10 / 11 | 9 / 8 |
| confidence | 10 | 4 / 9 | 5 / 7 | 9 / 10 | 7 / 9 |
| ignore | 11 | 2 / 9 | 6 / 10 | 11 / 11 | 8 / 10 |
| influence | 10 | 7 / 9 | 3 / 7 | 9 / 10 | 7 / 6 |
| position | 10 | 9 / 10 | 5 / 8 | 10 / 10 | 9 / 9 |
| sector | 10 | 8 / 9 | 1 / 6 | 10 / 10 | 10 / 10 |

## Paired exact McNemar test on 72 what-if questions

| Model | Only B correct | Only C correct | Two-sided p |
| --- | --- | --- | --- |
| opus | 4 | 22 | 0.000534 |
| haiku | 7 | 27 | 0.000821 |
| luna | 0 | 4 | 0.125000 |
| gemini | 8 | 7 | 1.000000 |

## Means over 100 questions, uncached prices as of 2026-12-21

| Model | Variant | Seconds | Input tokens | Output tokens | USD |
| --- | --- | --- | --- | --- | --- |
| opus | A | 8.71 | 16042.92 | 773.71 | 0.079646 |
| opus | B | 12.58 | 18940.18 | 1427.69 | 0.104315 |
| opus | C | 4.80 | 14586.45 | 408.63 | 0.066518 |
| haiku | A | 5.85 | 14591.25 | 976.75 | 0.001948 |
| haiku | B | 9.64 | 23616.17 | 1980.15 | 0.003352 |
| haiku | C | 3.16 | 14140.79 | 466.97 | 0.001648 |
| luna | A | 7.83 | 9299.84 | 691.79 | 0.001276 |
| luna | B | 10.28 | 17077.32 | 1198.91 | 0.002307 |
| luna | C | 2.98 | 7733.64 | 196.47 | 0.000872 |
| gemini | A | 13.28 | 12520.82 | 1232.86 | 0.015415 |
| gemini | B | 22.89 | 27712.48 | 2697.86 | 0.033991 |
| gemini | C | 7.23 | 9027.30 | 583.20 | 0.009853 |

Of 48 incorrect C answers to what-if questions, 48 contained the required numbers. The evaluator classified 41 as `false_claim`.

Across all questions the checker replaced 66 drafts. 15 became correct, 0 became incorrect, 50 stayed correct and 1 stayed incorrect.
