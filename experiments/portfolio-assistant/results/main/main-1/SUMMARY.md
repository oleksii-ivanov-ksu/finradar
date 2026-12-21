# Main set, run main-1

## All questions: correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 5/100 | 54/100 | 70/100 | 73/100 |
| haiku | 12/100 | 44/100 | 66/100 | 73/100 |
| luna | 25/100 | 94/100 | 95/100 | 95/100 |
| gemini | 11/100 | 69/100 | 66/100 | 71/100 |

## What-if questions (direct and free): correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 0/72 | 43/72 | 61/72 | 64/72 |
| haiku | 0/72 | 30/72 | 50/72 | 57/72 |
| luna | 5/72 | 68/72 | 72/72 | 72/72 |
| gemini | 3/72 | 58/72 | 57/72 | 62/72 |

## Ambiguous and unanswerable: correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 5/28 | 11/28 | 9/28 | 9/28 |
| haiku | 12/28 | 14/28 | 16/28 | 16/28 |
| luna | 20/28 | 26/28 | 23/28 | 23/28 |
| gemini | 8/28 | 11/28 | 9/28 | 9/28 |

## Error categories

| Variant | Categories |
|---|---|
| A | refused_computable 187, false_claim 84, missing_number 24, wrong_number 23, wrong_change 16, no_clarification 10, invented_or_advice 3 |
| B | false_claim 121, wrong_number 9, no_clarification 4, invented_or_advice 3, refused_computable 1, wrong_change 1 |
| C | false_claim 83, wrong_number 9, no_clarification 8, invented_or_advice 3 |
| C+check | false_claim 73, no_clarification 8, wrong_number 4, invented_or_advice 3 |

## Cost per answer (mean)

| Model | Variant | Answers | Requests | Input | Output | Seconds | Time or tool budget used up | Numbers checked | Held |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| opus | A | 100 | 2.2 | 16043 | 774 | 8.7 | 1 | 0 | 0 |
| opus | B | 100 | 1.9 | 18940 | 1428 | 12.6 | 0 | 0 | 0 |
| opus | C | 100 | 2.0 | 14586 | 409 | 4.8 | 0 | 74 | 31 |
| haiku | A | 100 | 2.0 | 14591 | 977 | 5.9 | 3 | 0 | 0 |
| haiku | B | 100 | 2.4 | 23616 | 1980 | 9.6 | 3 | 0 | 0 |
| haiku | C | 100 | 1.9 | 14141 | 467 | 3.2 | 0 | 73 | 16 |
| luna | A | 100 | 2.3 | 9300 | 692 | 7.8 | 5 | 0 | 0 |
| luna | B | 100 | 2.9 | 17077 | 1199 | 10.3 | 4 | 0 | 0 |
| luna | C | 100 | 1.9 | 7734 | 196 | 3.0 | 1 | 72 | 1 |
| gemini | A | 100 | 3.0 | 12521 | 1233 | 13.3 | 24 | 0 | 0 |
| gemini | B | 100 | 4.3 | 27712 | 2698 | 22.9 | 65 | 0 | 0 |
| gemini | C | 100 | 2.3 | 9027 | 583 | 7.2 | 1 | 77 | 18 |

## Failures over all attempts

| Model | Variant | Attempts without an answer | Requests in them | Failed tool calls |
|---|---|---:|---:|---:|
| opus | A | 0 | 0 | 4 |
| opus | B | 0 | 0 | 3 |
| opus | C | 0 | 0 | 2 |
| haiku | A | 0 | 0 | 27 |
| haiku | B | 0 | 0 | 8 |
| haiku | C | 0 | 0 | 2 |
| luna | A | 0 | 0 | 6 |
| luna | B | 0 | 0 | 4 |
| luna | C | 0 | 0 | 3 |
| gemini | A | 0 | 0 | 15 |
| gemini | B | 0 | 0 | 4 |
| gemini | C | 0 | 0 | 5 |

## Paired: Model-written code (B) and the ready tool (C, before the check), what-ifs

| Model | Both right | Only B | Only C | Neither |
|---|---:|---:|---:|---:|
| opus | 39 | 4 | 22 | 7 |
| haiku | 23 | 7 | 27 | 15 |
| luna | 68 | 0 | 4 | 0 |
| gemini | 50 | 8 | 7 | 7 |

## Paired: Before and after the number check (C and C+check), all questions

| Model | Both right | Only C | Only C+check | Neither |
|---|---:|---:|---:|---:|
| opus | 70 | 0 | 3 | 27 |
| haiku | 66 | 0 | 7 | 27 |
| luna | 95 | 0 | 0 | 5 |
| gemini | 66 | 0 | 5 | 29 |

Evaluator said correct although a required number is missing: 0.
