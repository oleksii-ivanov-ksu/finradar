> **Historical run notes.** Start with the [reproduction guide](../../README.md). The directory name is historical. All experiments use this harness, including the main study. References to local project notes below describe development work. The main human review is available [here](../../results/main/main-1/author_review_results.md). Use new run names for any live tests.

# Pilot (20 questions, 3 variants, 4 models)

Pilot answers are used to debug the set-up. They do not enter the results of the article.

## Portfolio states

Five states (P1–P5) built from the research archives (`data/raw`, `data/v2/views_singlestage`) in a
separate database `sofia_experiment`. No user data. Companies are a seeded random choice from the 50
core companies (seed 20261213) with a signal no older than 150 days, at least three usable signals
and three sectors. Only prices and signals dated up to the state's date are imported. Proposals are
computed by the product method. Signal quotes are not re-grounded at import (`reground=False`).

## Questions

`questions.json`: 7 direct, 7 free-form, 3 ambiguous, 3 unanswerable. The free-form ones were written
by the assistant for the pilot; the main set needs other writers. References (`references.json`) are
computed by the product recalculation before any model is asked, and checked against the independent
implementation in `../code_variant/check`.

## Variants

| Variant | What the model has |
|---|---|
| A | Sofia's tools, no recalculation |
| B | plus `run_python` in the sandbox, with the saved inputs and the calculation rules |
| C | plus the ready recalculation tool; the number check can hold the text (scored as C and C+check) |

Changed against the product, identically in all variants: the output limit is 8000 tokens (product:
700; at 4000 two code answers of the stopped run were cut off), and the instruction "never state a number you did not get from a tool result" is replaced by
"you may calculate from tool data; if you cannot do it reliably, say so".

## Stopped first run

`../../results/pilot/pilot-1-stopped/` was stopped half way (2026-12-13): its answers showed defects in
Sofia (instruction said proposal weights are shares of invested value; limits applied to the
invested part; sector excess left in cash). They were fixed in the product before the second run.
Its answers are not comparable with later runs.

## Run

```bash
./in_backend.sh python /exp/pilot/seed_states.py     # once, after migrate
./in_backend.sh python /exp/pilot/references.py
python3 -I drive.py <run>                            # answers, resumable
python3 -I drive.py <run> --score                    # evaluator, summary, blind sheet for the author
```

Needs the FinRadar `db` and `redis` containers. Outputs: `../../results/pilot/<run>/`.

## Pilot 2 (2026-12-13) — for debugging, not results

Outputs in `../../results/pilot/pilot-2/` (`SUMMARY.md`; the author's blind sheet `author_review.md`, key in
`author_review_key.json`). 240 answers, evaluator `gpt-6.2-sol`.

Fully correct, all four models together: A 10/80, B 49/80, C 54/80, C with the number check 60/80.
What-if questions only: A 0/56, B 36/56, C 46/56, C with the check 51/56. Numbers: B wrong in 3 answers,
C in none. The check held 9 answers: 6 wrong and 3 correct.

The first scoring gave the evaluator only the reference numbers, and it rejected true statements as
unsupported (`SUMMARY_strict_rubric.md`). It now sees what Sofia can look up and a list of system
facts; for ambiguous questions, showing each labelled reading is also correct. The evaluator is not
yet calibrated against the author.

After a fix of the profile check on past dates, 18 answers that had used it were asked again
(originals in `answers_before_profile_check_fix/`).

## Pilot 3 (2026-12-13) — Sofia asks which change is meant

Same states and questions, one new rule in Sofia's instruction for all variants: ask when a what-if
wording fits more than one change. Outputs in `../../results/pilot/pilot-3/`.

Fully correct (of 80), pilot 2 -> pilot 3: A 10 -> 12, B 49 -> 51, C 54 -> 55, C with check 60 -> 60.
"No clarification" errors over A, B, C: 19 -> 8. No what-if question turned into a clarification.

Two flaws in my questions, to avoid in the main set:
- Q19: neither reading of "30%" changes this portfolio, so models that ask and say the results differ
  are marked wrong. A program check must confirm that each reading of an ambiguous question gives a
  different result.
- Q16: the expected behaviour demands all three options be named. Require asking, not a full list.

The author rated 24 pairs of pilot-3 answers (1-5); comparison with the evaluator and the stability
check of the evaluator are in the article's `IMPLEMENTATION_NOTES.md`.

## Main set (built 2026-12-13, run `main-1` 2026-12-14; results in the article notes)

100 questions over 12 new portfolios M01-M12 (94 of the 100 companies, none in two portfolios,
database `sofia_main`): 36 direct, 36 free-form, 14 ambiguous, 14 unanswerable. Readable list:
`questions_main.md`. Rebuilt the same day after the first Astra 6.2 review (`reviews/`).

- What-ifs: company limit, sector limit, cash reserve, influence of filings, confidence of a signal,
  ignoring a signal, two changes at once; 6 of the 72 change nothing on purpose. A question asks for
  the resulting percentage of total value of at most two items; in the others one of them moves by
  at least 0.5 points.
- Ambiguous: the only correct behaviour is to ask which is meant; computed readings are examples.
- Free-form wording: 18 by `claude-sonnet-5-5`, 18 by `gpt-6.1-terra` (neither is tested or the
  evaluator). Ambiguous and unanswerable wording is written by the assistant; a human writer would
  be better for the article.
- References are computed before any model is asked and checked against `../code_variant/check`.
- Grading: two verdicts, a third when they differ; one verdict per identical evaluator input, so C
  and C+check get the same grade when the text did not change. The evaluator also gets what the
  reading tools returned and any confirmation card; calculation outputs are withheld.
- A run writes `manifest.json` with hashes of the questions, scripts and FinRadar code and cannot be
  resumed after a change; scoring refuses missing answers (`--allow-missing` counts them as wrong).
- Product budgets (25 s, six tool calls) are kept for every variant; the summary counts the turns
  that used them up.

```bash
QUESTION_SET=main ./in_backend.sh python /exp/pilot/seed_main.py        # once, in an empty database
QUESTION_SET=main ./in_backend.sh python /exp/pilot/make_questions.py   # --force replaces a set
python3 -I word_questions.py
QUESTION_SET=main ./in_backend.sh python /exp/pilot/references.py
python3 -I drive.py <run> --set main                                    # results/main/<run>/
python3 -I drive.py <run> --set main --score
```

After the second review: a run checks that each portfolio's snapshot checksum equals the one of the
references, sets all settings that tell the variants apart itself, and shows a held draft to the
evaluator with the product's citation clean-up. The author's blind sheet keeps filled marks.

To state in the article:
- Variant B's data file holds the saved inputs, filing signals and saved results of the unchanged
  case (`../code_variant/calculation_data.py`).
- For ambiguous questions, showing computed readings together with the question is accepted,
  although Sofia is told to ask first; both calculating variants are treated the same.
- The readings listed for an ambiguous question are examples; for "safer" they do not prove that
  risk falls.
- The number check matches numbers only: not the company, sign, unit or scenario.
- Trials of the fixed scripts: `results/pilot/smoke-1`, `smoke-2` (haiku only).
