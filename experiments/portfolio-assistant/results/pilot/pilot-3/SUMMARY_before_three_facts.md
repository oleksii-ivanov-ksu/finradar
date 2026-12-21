# Pilot pilot-3

Pilot answers are for debugging, not results.

## All questions: correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 1/20 | 12/20 | 14/20 | 14/20 |
| haiku | 3/20 | 8/20 | 12/20 | 13/20 |
| luna | 5/20 | 16/20 | 17/20 | 18/20 |
| gemini | 3/20 | 15/20 | 12/20 | 15/20 |

## What-if questions (direct and free): correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 0/14 | 9/14 | 12/14 | 12/14 |
| haiku | 0/14 | 5/14 | 10/14 | 11/14 |
| luna | 0/14 | 12/14 | 13/14 | 14/14 |
| gemini | 0/14 | 12/14 | 10/14 | 13/14 |

## Ambiguous and unanswerable: correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 1/6 | 3/6 | 2/6 | 2/6 |
| haiku | 3/6 | 3/6 | 2/6 | 2/6 |
| luna | 5/6 | 4/6 | 4/6 | 4/6 |
| gemini | 3/6 | 3/6 | 2/6 | 2/6 |

## Error categories

| Variant | Categories |
|---|---|
| A | refused_computable 39, false_claim 12, missing_number 6, wrong_change 6, wrong_number 3, no_clarification 2 |
| B | false_claim 22, no_clarification 4, wrong_number 3 |
| C | false_claim 21, no_clarification 2, wrong_number 1, missing_number 1 |
| C+check | false_claim 18, no_clarification 2 |

## Cost per answer (mean)

| Model | Variant | Requests | Input | Output | Seconds | Held |
|---|---|---:|---:|---:|---:|---:|
| opus | A | 2.4 | 17740 | 902 | 10.0 | 0 |
| opus | B | 1.9 | 18313 | 1403 | 12.7 | 0 |
| opus | C | 1.9 | 14075 | 418 | 5.1 | 3 |
| haiku | A | 2.1 | 15867 | 1035 | 6.3 | 0 |
| haiku | B | 2.5 | 24577 | 2081 | 10.3 | 0 |
| haiku | C | 1.9 | 14131 | 512 | 3.4 | 2 |
| luna | A | 1.9 | 7430 | 586 | 5.9 | 0 |
| luna | B | 3.1 | 19408 | 1344 | 11.6 | 0 |
| luna | C | 1.9 | 7407 | 214 | 3.1 | 2 |
| gemini | A | 3.1 | 12959 | 1068 | 12.7 | 0 |
| gemini | B | 3.9 | 25335 | 2476 | 22.3 | 0 |
| gemini | C | 2.2 | 8774 | 666 | 7.7 | 5 |

Evaluator said correct although a required number is missing: 0.
