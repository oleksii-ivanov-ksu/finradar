# Pilot smoke

Pilot answers are for debugging, not results.

## All questions: correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 0/1 | 0/1 | 1/1 | 1/1 |
| haiku | 0/1 | 0/1 | 1/1 | 1/1 |
| luna | 0/1 | 0/1 | 1/1 | 1/1 |
| gemini | 0/1 | 1/1 | 1/1 | 1/1 |

## What-if questions (direct and free): correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 0/1 | 0/1 | 1/1 | 1/1 |
| haiku | 0/1 | 0/1 | 1/1 | 1/1 |
| luna | 0/1 | 0/1 | 1/1 | 1/1 |
| gemini | 0/1 | 1/1 | 1/1 | 1/1 |

## Ambiguous and unanswerable: correct by the evaluator

| Model | A | B | C | C+check |
|---|---|---|---|---|
| opus | 0/0 | 0/0 | 0/0 | 0/0 |
| haiku | 0/0 | 0/0 | 0/0 | 0/0 |
| luna | 0/0 | 0/0 | 0/0 | 0/0 |
| gemini | 0/0 | 0/0 | 0/0 | 0/0 |

## Error categories

| Variant | Categories |
|---|---|
| A | wrong_number 2, missing_number 1, refused_computable 1 |
| B | false_claim 2, wrong_change 1 |
| C |  |
| C+check |  |

## Cost per answer (mean)

| Model | Variant | Requests | Input | Output | Seconds | Held |
|---|---|---:|---:|---:|---:|---:|
| opus | A | 2.0 | 14059 | 680 | 8.3 | 0 |
| opus | B | 4.0 | 41752 | 3242 | 26.9 | 0 |
| opus | C | 2.0 | 14704 | 340 | 4.2 | 0 |
| haiku | A | 2.0 | 14686 | 871 | 6.5 | 0 |
| haiku | B | 2.0 | 19165 | 2123 | 10.3 | 0 |
| haiku | C | 2.0 | 14704 | 320 | 3.1 | 0 |
| luna | A | 2.0 | 8373 | 737 | 7.9 | 0 |
| luna | B | 3.0 | 16427 | 1256 | 9.9 | 0 |
| luna | C | 2.0 | 7853 | 115 | 1.9 | 0 |
| gemini | A | 3.0 | 12588 | 414 | 8.0 | 0 |
| gemini | B | 5.0 | 28201 | 1870 | 21.9 | 0 |
| gemini | C | 2.0 | 7546 | 536 | 6.9 | 0 |

Evaluator said correct although a required number is missing: 0.
