# Pilot smoke-1

Pilot answers are for debugging, not results.

## All questions: correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 0/0 | 0/0 | 0/0 | 0/0 |
| haiku | 0/3 | 1/3 | 1/3 | 1/3 |
| luna | 0/0 | 0/0 | 0/0 | 0/0 |
| gemini | 0/0 | 0/0 | 0/0 | 0/0 |

## What-if questions (direct and free): correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 0/0 | 0/0 | 0/0 | 0/0 |
| haiku | 0/2 | 1/2 | 1/2 | 1/2 |
| luna | 0/0 | 0/0 | 0/0 | 0/0 |
| gemini | 0/0 | 0/0 | 0/0 | 0/0 |

## Ambiguous and unanswerable: correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 0/0 | 0/0 | 0/0 | 0/0 |
| haiku | 0/1 | 0/1 | 0/1 | 0/1 |
| luna | 0/0 | 0/0 | 0/0 | 0/0 |
| gemini | 0/0 | 0/0 | 0/0 | 0/0 |

## Error categories

| Variant | Categories |
|---|---|
| A | refused_computable 1, missing_number 1, false_claim 1 |
| B | false_claim 2 |
| C | false_claim 2 |
| C+check | false_claim 2 |

## Cost per answer (mean)

| Model | Variant | Answers | Requests | Input | Output | Seconds | Time or tool budget used up | Numbers checked | Held |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| haiku | A | 3 | 2.3 | 17592 | 1020 | 6.2 | 0 | 0 | 0 |
| haiku | B | 3 | 2.3 | 23143 | 1872 | 9.5 | 0 | 0 | 0 |
| haiku | C | 3 | 2.0 | 15074 | 585 | 3.8 | 0 | 2 | 0 |

## Paired: Model-written code (B) and the ready tool (C, before the check), what-ifs

| Model | Both right | Only B | Only C | Neither |
|---|---:|---:|---:|---:|
| haiku | 1 | 0 | 0 | 1 |

## Paired: Before and after the number check (C and C+check), all questions

| Model | Both right | Only C | Only C+check | Neither |
|---|---:|---:|---:|---:|
| haiku | 1 | 0 | 0 | 2 |

Evaluator said correct although a required number is missing: 0.
