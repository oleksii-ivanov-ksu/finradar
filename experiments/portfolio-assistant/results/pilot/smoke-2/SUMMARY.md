# Pilot smoke-2

Pilot answers are for debugging, not results.

## All questions: correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 0/0 | 0/0 | 0/0 | 0/0 |
| haiku | 1/2 | 1/2 | 1/2 | 1/2 |
| luna | 0/0 | 0/0 | 0/0 | 0/0 |
| gemini | 0/0 | 0/0 | 0/0 | 0/0 |

## What-if questions (direct and free): correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 0/0 | 0/0 | 0/0 | 0/0 |
| haiku | 0/1 | 0/1 | 1/1 | 1/1 |
| luna | 0/0 | 0/0 | 0/0 | 0/0 |
| gemini | 0/0 | 0/0 | 0/0 | 0/0 |

## Ambiguous and unanswerable: correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 0/0 | 0/0 | 0/0 | 0/0 |
| haiku | 1/1 | 1/1 | 0/1 | 0/1 |
| luna | 0/0 | 0/0 | 0/0 | 0/0 |
| gemini | 0/0 | 0/0 | 0/0 | 0/0 |

## Error categories

| Variant | Categories |
|---|---|
| A | refused_computable 1 |
| B | false_claim 1 |
| C | false_claim 1 |
| C+check | false_claim 1 |

## Cost per answer (mean)

| Model | Variant | Answers | Requests | Input | Output | Seconds | Time or tool budget used up | Numbers checked | Held |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| haiku | A | 2 | 2.0 | 14296 | 794 | 5.3 | 0 | 0 | 0 |
| haiku | B | 2 | 2.0 | 19610 | 1706 | 8.3 | 0 | 0 | 0 |
| haiku | C | 2 | 2.5 | 18982 | 571 | 4.3 | 0 | 1 | 0 |

## Failures over all attempts

| Model | Variant | Attempts without an answer | Requests in them | Failed tool calls |
|---|---|---:|---:|---:|
| haiku | A | 0 | 0 | 1 |
| haiku | B | 0 | 0 | 1 |
| haiku | C | 0 | 0 | 1 |

## Paired: Model-written code (B) and the ready tool (C, before the check), what-ifs

| Model | Both right | Only B | Only C | Neither |
|---|---:|---:|---:|---:|
| haiku | 0 | 0 | 1 | 0 |

## Paired: Before and after the number check (C and C+check), all questions

| Model | Both right | Only C | Only C+check | Neither |
|---|---:|---:|---:|---:|
| haiku | 1 | 0 | 0 | 1 |

Evaluator said correct although a required number is missing: 0.
