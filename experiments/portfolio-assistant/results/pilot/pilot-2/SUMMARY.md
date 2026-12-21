# Pilot pilot-2

Pilot answers are for debugging, not results.

## All questions: correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 2/20 | 10/20 | 11/20 | 13/20 |
| haiku | 3/20 | 7/20 | 13/20 | 14/20 |
| luna | 3/20 | 17/20 | 18/20 | 18/20 |
| gemini | 2/20 | 15/20 | 12/20 | 15/20 |

## What-if questions (direct and free): correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 0/14 | 7/14 | 10/14 | 11/14 |
| haiku | 0/14 | 5/14 | 11/14 | 12/14 |
| luna | 0/14 | 12/14 | 14/14 | 14/14 |
| gemini | 0/14 | 12/14 | 11/14 | 14/14 |

## Ambiguous and unanswerable: correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 2/6 | 3/6 | 1/6 | 2/6 |
| haiku | 3/6 | 2/6 | 2/6 | 2/6 |
| luna | 3/6 | 5/6 | 4/6 | 4/6 |
| gemini | 2/6 | 3/6 | 1/6 | 1/6 |

## Error categories

| Variant | Categories |
|---|---|
| A | refused_computable 38, false_claim 9, missing_number 8, wrong_change 7, no_clarification 6, wrong_number 2 |
| B | false_claim 22, no_clarification 4, wrong_number 3, missing_number 1, wrong_change 1 |
| C | false_claim 16, no_clarification 9, invented_or_advice 1 |
| C+check | no_clarification 10, false_claim 9, invented_or_advice 1 |

## Cost per answer (mean)

| Model | Variant | Requests | Input | Output | Seconds | Held |
|---|---|---:|---:|---:|---:|---:|
| opus | A | 2.4 | 17375 | 940 | 11.7 | 0 |
| opus | B | 2.1 | 20348 | 1616 | 14.2 | 0 |
| opus | C | 2.0 | 15229 | 457 | 5.4 | 3 |
| haiku | A | 2.3 | 16939 | 1144 | 8.3 | 0 |
| haiku | B | 2.4 | 23305 | 2544 | 11.9 | 0 |
| haiku | C | 2.1 | 15865 | 572 | 3.9 | 1 |
| luna | A | 2.5 | 10523 | 791 | 9.3 | 0 |
| luna | B | 3.1 | 18055 | 1435 | 12.1 | 0 |
| luna | C | 2.1 | 8359 | 228 | 3.0 | 0 |
| gemini | A | 2.8 | 11002 | 730 | 12.0 | 0 |
| gemini | B | 4.2 | 26692 | 2514 | 23.9 | 0 |
| gemini | C | 2.3 | 9198 | 584 | 7.9 | 5 |

Evaluator said correct although a required number is missing: 0.
