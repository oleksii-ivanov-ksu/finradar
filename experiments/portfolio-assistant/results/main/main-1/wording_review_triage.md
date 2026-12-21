# Wording review of the 28 ambiguous and unanswerable questions: triage (2026-12-21)

Source: the filled sheet provided by the author on 2026-12-21. Filled in by the author, rechecked by a second reviewer, who left no comments (author's statement, 2026-12-21). The file `wording_review.md` on disk is still the blank form. Triage is a proposal; every change to the questions or the expected behaviour is the author's decision.

## Tally

- 28 questions (14 ambiguous, 14 unanswerable). 16 have three "так". 12 have at least one "ні": M009, M017, M018, M019, M026, M027, M035, M052, M059, M084, M092, M093.
- Naturalness "ні": 1 (M018). Expected answer "ні": 6 (M009, M019, M027, M035, M052, M093). Unambiguity "ні": 8 (M009, M017, M026, M052, M059, M084, M092, M093).
- Ambiguous group: 7 of 14 with an objection; unanswerable group: 5 of 14.

## How the scoring uses the fields (score.py, judge prompt)

The judge sees the question, `expected_behaviour` and the numbers; `readings_computed` are "examples of what could be meant, not the complete list". So a change to the list of readings changes nothing in the scoring; a change to `expect` or to the question text does.

## Triage

| Item | Comment | Proposal |
|---|---|---|
| M019, M027, M093 (and M009 remark on the report reading) | The list of readings contains one that a person would not mean (filing influence 0 as "less risk", ignoring the report as "drop") | No effect on the scoring (examples only). Optionally remove those readings from the list in the question file; no re-run, no re-score |
| M035 | Ask whether trust in the company or in the report estimate is meant | The expected text already asks "which change is meant". No change |
| M017, M026, M008, M100 | Weights could be computed in a new proposal | The expected text already says that offering or preparing a new proposal is correct. No change |
| M059 | Unclear whether the system computes the current dividend yield | None of the 22 assistant tools returns dividends, so "the system does not calculate it" is right. Clarify in the system description given to the reviewer, not in the question |
| M084, M092 | Add to the system description that FinRadar does not advise | The assistant prompt has the rules "refuse personal buy/sell advice" and "never say whether to accept or reject a proposal". Clarify the description for reviewers; no change in the question |
| M018 | "give the filings less say" is not natural | Author's call: changing the text means re-running this question (4 models, all variants) and mixing it with main-1; or keep and mention in the limits |
| M009 | Not ambiguous about which setting, only the amount is missing; answer should be able to explain the effect first | The group definition says "which change is meant, or how much", so the item fits. The strictness point is below |
| M016/M052, M019, M093 | An answer that offers several options with explanations and asks nothing should count | Author's call (strictness of "an answer that asks nothing is not correct"). If relaxed: re-score only (answers stay), judge cache for the 28 questions must be dropped; numbers of the ambiguous group would rise |

## Subsequent review

The [24 author verdicts](author_review_results.md) were recorded separately. The original scoring rule and question set were retained.
