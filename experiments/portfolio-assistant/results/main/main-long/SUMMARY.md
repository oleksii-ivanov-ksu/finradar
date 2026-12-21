# Main set, run main-long (PART of the set: not a result)

## All questions: correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 0/0 | 0/0 | 0/0 | 0/0 |
| haiku | 0/0 | 0/0 | 0/0 | 0/0 |
| luna | 0/0 | 0/0 | 0/0 | 0/0 |
| gemini | 10/100 | 72/100 | 66/100 | 75/100 |

## What-if questions (direct and free): correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 0/0 | 0/0 | 0/0 | 0/0 |
| haiku | 0/0 | 0/0 | 0/0 | 0/0 |
| luna | 0/0 | 0/0 | 0/0 | 0/0 |
| gemini | 2/72 | 57/72 | 56/72 | 65/72 |

## Ambiguous and unanswerable: correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 0/0 | 0/0 | 0/0 | 0/0 |
| haiku | 0/0 | 0/0 | 0/0 | 0/0 |
| luna | 0/0 | 0/0 | 0/0 | 0/0 |
| gemini | 8/28 | 15/28 | 10/28 | 10/28 |

## Error categories

| Variant | Categories |
|---|---|
| A | refused_computable 39, false_claim 28, wrong_number 13, missing_number 6, no_clarification 3, wrong_change 1 |
| B | false_claim 25, no_clarification 3 |
| C | false_claim 24, no_clarification 5, wrong_number 5 |
| C+check | false_claim 17, no_clarification 6, wrong_number 2 |

## Cost per answer (mean)

| Model | Variant | Answers | Requests | Input | Output | Seconds | Time or tool budget used up | Numbers checked | Held |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| gemini | A | 100 | 3.1 | 13211 | 902 | 14.2 | 6 | 0 | 0 |
| gemini | B | 100 | 5.1 | 36395 | 2945 | 33.5 | 3 | 0 | 0 |
| gemini | C | 100 | 2.3 | 9044 | 603 | 8.4 | 0 | 79 | 19 |

## Failures over all attempts

| Model | Variant | Attempts without an answer | Requests in them | Failed tool calls |
|---|---|---:|---:|---:|
| gemini | A | 0 | 0 | 8 |
| gemini | B | 0 | 0 | 4 |
| gemini | C | 0 | 0 | 4 |

## Paired: Model-written code (B) and the ready tool (C, before the check), what-ifs

| Model | Both right | Only B | Only C | Neither |
|---|---:|---:|---:|---:|
| gemini | 46 | 11 | 10 | 5 |

## Paired: Before and after the number check (C and C+check), all questions

| Model | Both right | Only C | Only C+check | Neither |
|---|---:|---:|---:|---:|
| gemini | 66 | 0 | 9 | 25 |

Evaluator said correct although a required number is missing: 0.
