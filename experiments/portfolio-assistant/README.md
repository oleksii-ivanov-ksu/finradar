# FinRadar portfolio assistant experiment

Research materials for **«Архітектура та оцінювання LLM-асистента в системі підтримки портфельних рішень»** (Architecture and evaluation of an LLM assistant in a portfolio decision support system).

[Worked example](example.md) · [100 questions](experiment/pilot/questions_main.md) · [Recorded answers](results/main/main-1/answers) · [Main results](results/main/main-1/SUMMARY.md) · [Paired tests and costs](results/tables.md) · [Human review](results/main/main-1/author_review_results.md)

What happens if an investor lowers the sector limit from 40% to 30%? In [M004](example.md), the expected portfolio shares are 10.55% for AES and 10.49% for DTE. The assistant can report both numbers correctly and still make a false claim about the original allocation. The study evaluates two components separately. One recalculates the allocation from saved inputs. The other checks the numbers in the draft before showing it to the user.

![FinRadar assistant, one turn of the dialogue](figures/fig1_architecture.png)

## Main study

The [main run](results/main/main-1) used 12 historical model portfolios with 94 distinct companies. Each of four language models answered the same 100 questions under three conditions. The 72 what-if questions include 36 direct and 36 free formulations. Another 14 questions require clarification and 14 are outside the system's capabilities.

| Condition | How the answer was produced |
| --- | --- |
| A | Assistant tools without a dedicated recalculation tool or Python execution |
| B | The model wrote Python using [the calculation rules](experiment/code_variant/calculation_rules.md) and saved inputs. The code ran in a separate container. |
| C | FinRadar recalculated the proposed allocation on a copy of the saved inputs. The draft was scored before checking its numbers. |
| C+check | The same C response after the program checked its numbers and, when necessary, substituted a fixed message containing the calculated result |

**1,200 generated answers** yielded **1,600 scored records**. C+check reuses the C generation. The evaluator saw reference values, the question, the answer and supporting context, with model and condition hidden. A false or unsupported statement makes the answer incorrect even if it contains all the required numbers. The evaluator voted twice and a third time on disagreements. Identical evaluator inputs reused the cached verdict.

| Correct out of 100 | A | B | C | C+check |
| --- | ---: | ---: | ---: | ---: |
| Claude Opus 5.5 | 5 | 54 | 70 | 73 |
| Claude Haiku 5.5 | 12 | 44 | 66 | 73 |
| GPT-6 Luna | 25 | 94 | 95 | 95 |
| Gemini 3.8 Flash | 11 | 69 | 66 | 71 |

The checker replaced 66 of 400 drafts. Fifteen became correct, 50 stayed correct and one stayed incorrect. The check tests numerical matches. It cannot establish whether a value refers to the right company, sign, unit or scenario. The author and evaluator agreed on 17 of 24 sampled answers. The [review record](results/main/main-1/author_review_results.md) discusses all seven disagreements.

![Correct responses and time per answer](figures/fig2_results.png)

## Reproduce the results offline

Run the commands from this directory. The first three use the Python standard library only (tested with Python 3.12). They require no API keys, database, Docker or model calls. The verifier reads the recorded texts as data and never executes code from an answer.

```sh
cd experiments/portfolio-assistant  # from the repository root
python3 -I verify.py
python3 -I verify.py --question M004
python3 -I verify.py | diff -u results/tables.md -
```

To check the entire distribution, run `shasum -a 256 -c SHA256SUMS` from this directory.

The verifier checks both run manifests, question and portfolio IDs, complete coverage, answer hashes and cached verdicts. It rebuilds both summaries and blind-review keys in a temporary directory. It also calculates the group and type breakdowns, exact two-sided McNemar tests on paired what-if answers and mean costs from the [recorded token prices](results/pricing_openrouter_2026-12-21.json). Costs assume uncached tokens. The script uses the saved judgments, so it checks their consistency without asking a model to judge them again.

To recompute the numerical references independently, use a Python environment with NumPy installed.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install numpy==2.3.5
.venv/bin/python replay.py
```

A successful run reports these counts.

```text
Main: 12 portfolios, 72 what-ifs, 30 alternative readings matched
Pilot: 5 portfolios, 14 what-ifs, 0 alternative readings matched
```

The 30 readings are computable interpretations of ambiguous questions. They do not add observations to the 100-question sample. The [independent implementation](experiment/code_variant/check/independent_check.py) was written by a separate AI agent from the rules. A [separate comparison](experiment/code_variant/check/result.txt) tested 18,000 cases on 2,000 generated portfolios.

## Data and code

| Location | Contents |
| --- | --- |
| [Question set](experiment/pilot/questions_main.json) | IDs M001–M100, portfolio IDs, groups, changes, requested outputs and expected behaviour |
| [Portfolio states](experiment/pilot/states_main.json) · [numerical inputs](experiment/pilot/calculations_main.json) | Dates, constraints, companies and signals, covariance matrices, admitted views, settings and original allocations for M01–M12 |
| [References](experiment/pilot/references_main.json) | Reference values, alternative readings, holdings, filing evidence, snapshot IDs and independent results |
| [Answer traces](results/main/main-1/answers) | One JSON object per line, by model and variant. Includes requests, generated code where recorded, tool calls, draft, delivered text, time, token counts and budget flags. |
| [Scores](results/main/main-1/scores.jsonl) · [verdict cache](results/main/main-1/judge_cache.jsonl) | Per-answer labels, explanations, votes and content hashes |
| [Blind form](results/main/main-1/author_review.md) · [key](results/main/main-1/author_review_key.json) · [completed review](results/main/main-1/author_review_results.md) | A sample of 12 accepted and 12 rejected answers. [Question wording review](results/main/main-1/wording_review_triage.md) is separate. |
| [Experiment harness](experiment/pilot) | Seeding, question construction, model configuration, runner, evaluator prompt, grading and reporting. The historical folder name covers both main and pilot runs. |
| [Variant B](experiment/code_variant) | Calculation description, data export, sandbox, broker, and numerical cross-check |
| [Runtime snapshot](runtime) | FinRadar source files used by the experiment. The application outside this folder may evolve independently. |
| [Gemini sensitivity run](results/main/main-long) | 300 answers and 400 scored records with 120 seconds, 10 requests and 12 tool executions per turn. Only Gemini ran here, so the generic summary marks the other models as missing. |
| [Development runs](results/pilot) | Smoke tests, stopped run, subsequent pilots, historical scoring and stability checks. These records are excluded from the main results. |
| [Figures](figures) | Architecture, correctness, latency and estimated cost |

Join answers and scores by question `id`, model (`model_key` in answers, `model` in scores) and `variant`. For A, B and C use `raw`. For C+check use the corresponding C record's `delivered` field. The `held` flag identifies substitutions. Large JSON files may exceed GitHub's preview limit. Use a local checkout to inspect them.

## Provenance and live runs

The [original manifest](results/main/main-1/manifest.json) records SHA-256 hashes under paths from the research workspace. The verifier maps the experiment paths into this directory and the FinRadar paths into [runtime](runtime). All 60 listed files are included. The runtime also includes the proposal service, profile compliance service and backend settings. For the numerical replay, the calculation files contain the inputs available to variant B and the ID of the original snapshot. The ID refers to the full historical snapshot. The reduced calculation files have their own checksums in [SHA256SUMS](SHA256SUMS).

The data describe synthetic portfolios built from historical market observations and filing signals. Addresses ending in `@experiment.local` are synthetic fixture identifiers. The archive excludes credentials, database dumps, infrastructure logs, reviewer names and the upstream bulk market and filing archives. Question development notes in [reviews](experiment/pilot/reviews) describe earlier revisions.

New model calls are optional, incur costs and can return different answers. The [historical run instructions](experiment/pilot/README.md) assume a dedicated, isolated FinRadar installation and a separately supplied research archive. To reconstruct the application source from a full Git checkout, start in this directory:

```sh
export FINRADAR="$(mktemp -d)/finradar"
mkdir -p "$FINRADAR"
git -C ../.. archive 404c83f0a45e9ed1b45c68e9729f25feac4719df | tar -x -C "$FINRADAR"
cp -R runtime/backend runtime/packages "$FINRADAR/"
```

Use a disposable environment for any live run. Configure the backend image, empty experiment databases, migrations, Redis, the model routes in [models.py](experiment/pilot/models.py) and an OpenAI-compatible gateway. Set `RESEARCH` to the external project containing `data/raw`, `data/v2/views_singlestage` and `config/universe.yaml`. The public host scripts read `GATEWAY_KEY` from the environment and require explicit paths instead of relying on the author's machine. Keep credentials outside Git. Use a separate copy of the experiment and a fresh run name. Regenerating states, questions or references may overwrite files and change their hashes. The offline commands above are sufficient to check the published results.
