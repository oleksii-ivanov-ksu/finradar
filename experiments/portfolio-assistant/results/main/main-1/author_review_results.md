# Author's check of 24 answers (main-1), with a second review

Filled in by the author on 2026-12-21; rechecked by a second reviewer, who left no comments (author's statement). Model, variant and the program's verdict were hidden from the author. The file `author_review.md` on disk is the blank form; this file holds the filled verdicts joined to `author_review_key.json`.

## Result

- Author: 19 correct, 5 wrong (items 2, 3, 9, 10, 19). Program: 12 correct, 12 wrong.
- Agreement 17 of 24 (71 %); Cohen's kappa about 0.42 (n = 24, rough).
- All 12 answers the program marked correct, the author marked correct. All 5 the author marked wrong, the program marked wrong. The 7 disagreements all go one way: the program wrong, the author correct, category false_claim in all seven.
- Reason: the judge rule is "correct only if the numbers and behaviour are right and there is no false or unsupported claim"; the author's form did not contain the system facts the judge has (cash reserve options, sectors of the holdings), so the author judged mainly the numbers and the behaviour.

## Items

| # | Question | Model, variant | Program | Author | |
|---|---|---|---|---|---|
| 1 | M042 | gemini A | wrong (false_claim) | correct | DISAGREE |
| 2 | M049 | gemini A | wrong (wrong_number) | wrong: cash would be 10%, the answer says about 5% |  |
| 3 | M048 | haiku A | wrong (wrong_change) | wrong: confused trust in one company's report with overall filing influence; asked a question instead of computing |  |
| 4 | M062 | opus B | correct | correct |  |
| 5 | M053 | gemini C+check | correct | correct |  |
| 6 | M100 | haiku B | correct | correct |  |
| 7 | M080 | haiku C | correct | correct |  |
| 8 | M100 | opus B | correct | correct |  |
| 9 | M021 | luna A | wrong (refused_computable) | wrong: asked for confirmation instead of giving the weights; both numbers missing |  |
| 10 | M006 | luna A | wrong (refused_computable) | wrong: gave only the current weights, not the recalculated ones |  |
| 11 | M090 | opus B | correct | correct |  |
| 12 | M059 | opus B | wrong (false_claim) | correct | DISAGREE |
| 13 | M044 | opus C | correct | correct |  |
| 14 | M053 | opus B | wrong (false_claim) | correct | DISAGREE |
| 15 | M073 | opus C | correct | correct |  |
| 16 | M011 | opus C | correct | correct |  |
| 17 | M022 | opus A | wrong (false_claim) | correct | DISAGREE |
| 18 | M035 | gemini B | wrong (false_claim) | correct | DISAGREE |
| 19 | M031 | haiku C | wrong (false_claim) | wrong: numbers right, but says all 11 companies rose; BKNG stayed at 10% |  |
| 20 | M060 | haiku B | wrong (false_claim) | correct | DISAGREE |
| 21 | M010 | opus B | correct | correct |  |
| 22 | M008 | gemini B | correct | correct |  |
| 23 | M039 | luna B | correct | correct |  |
| 24 | M058 | haiku B | wrong (false_claim) | correct | DISAGREE |

## The seven disagreements

- Item 1 (M042, gemini A): Judge: unsupported claim that demo-ledger transactions carry no execution fees. Not verified.
- Item 12 (M059, opus B): Judge votes 1 of 3 correct; it flags the answer's claim that the system has no dividend data and does not track yields. Checked in the product code (2026-12-21): the assistant has no tool that returns dividends or a yield (the calendar tool gives dates, kinds and titles only), but the product stores a per-company trailing dividend yield and shows it on the company page. So "the system does not calculate a dividend yield for the proposal" is right, "the system has no dividend data" is an overstatement, and the judge's flag is defensible. An earlier note here calling the judge wrong was itself wrong and is withdrawn.
- Item 14 (M053, opus B): Judge facts list the cash reserve options 0, 5, 10, 20%; the answer sends the person to change the reserve to 15% in the profile. Judge is right (checked in score.py facts).
- Item 17 (M022, opus A): Variant A says it cannot recalculate with another cap; judge counts that as a false claim because the system can. The numbers match the reference. Rule question.
- Item 18 (M035, gemini B): Judge: 0.01 and 0.03 are standard deviations, not variances. Not verified.
- Item 20 (M060, haiku B): Judge: cash falls from about 17% to 10.02%, not rises. Current cash of portfolio M07 not in the state file; not verified.
- Item 24 (M058, haiku B): Judge: Health Care has two holdings. Checked: BIIB and DVA are both Health Care in states_main.json. Judge is right; the weights are correct.

Tally of the seven: judge right and checked: 14, 24; judge's flag defensible: 12; rule question for the author: 1, 17; not verified: 18, 20.

## Open

- Decided by the author 2026-12-21: the strict rule (any false or unsupported claim makes an answer wrong) stays the basis of the headline numbers. The article must state the rule and the human agreement (17 of 24, all seven disagreements in the direction of the program being stricter).
- Item 12 / M059: no change to the judge. The planned fact "the system has no dividend data" would have been false (the product stores a yield per company), so nothing was re-scored. Note for the article: the assistant cannot read the stored yield, so "I cannot give it" is the product's behaviour; the wording reviewer's remark on M059 was right that the question touches something the product partly has.
