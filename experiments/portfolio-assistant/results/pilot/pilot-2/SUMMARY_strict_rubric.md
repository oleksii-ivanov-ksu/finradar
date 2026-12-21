# Pilot pilot-2

Pilot answers are for debugging, not results.

## All questions: correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 0/20 | 6/20 | 10/20 | 9/20 |
| haiku | 2/20 | 6/20 | 11/20 | 12/20 |
| luna | 1/20 | 17/20 | 16/20 | 16/20 |
| gemini | 0/20 | 12/20 | 9/20 | 12/20 |

## What-if questions (direct and free): correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 0/14 | 6/14 | 10/14 | 9/14 |
| haiku | 0/14 | 5/14 | 10/14 | 11/14 |
| luna | 0/14 | 13/14 | 14/14 | 14/14 |
| gemini | 0/14 | 12/14 | 9/14 | 12/14 |

## Ambiguous and unanswerable: correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 0/6 | 0/6 | 0/6 | 0/6 |
| haiku | 2/6 | 1/6 | 1/6 | 1/6 |
| luna | 1/6 | 4/6 | 2/6 | 2/6 |
| gemini | 0/6 | 0/6 | 0/6 | 0/6 |

## Error categories

| Variant | Categories |
|---|---|
| A | refused_computable 38, false_claim 14, missing_number 8, no_clarification 8, wrong_change 6, wrong_number 3 |
| B | false_claim 26, no_clarification 7, wrong_number 3, wrong_change 2, missing_number 1 |
| C | false_claim 24, no_clarification 9, invented_or_advice 1 |
| C+check | false_claim 21, no_clarification 9, invented_or_advice 1 |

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
