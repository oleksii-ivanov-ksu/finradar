# Sources (outside this repo, read-only)

Root: `/Users/oleksii_ivanov/Projects/university/FilingAwareLLMViewsforPortfolioOptimization/`

| File | What |
|---|---|
| `dissertation/01_METHOD.md` | the method (extraction, reasoning, evaluation protocol), novelty statements |
| `dissertation/02_WEB_SYSTEM_CONCEPT.md` | modules M1–M6, user flow |
| `dissertation/04_WEB_SYSTEM_SPEC.md` | personas, features F1–F8, pages S1–S12, components |
| `dissertation/WEB_SYSTEM_REQUIREMENTS.md` | strict requirements: FR/NFR, data model §9, analytics honesty §10, LLM boundary §11 |
| `dissertation/05_UPDATED_PLAN.md` | dissertation structure and next stages |
| `src/singlestage/singlestage.py` | one-stage generator (prompts, schema, grounding of quotes) |
| `src/extraction/{parser,chunker,grounding}.py` | SEC HTML parser, token chunker, grounding validator |
| `src/optimization/{black_litterman,optimizer,covariance}.py` | BL posterior, tilt / MVO, rolling covariance |
| `src/reasoning/calibration.py` | confidence → sigma |
| `src/data/fmp_client.py` | FMP client (needs timeouts, cache, key-safe logging) |
| `data/v2/views_singlestage/` | ready one-stage views 2006–2025 (hybrid import) |
| `data/v2/analysis/architecture_comparison.md` | why one-stage: results vs two-stage |
| `config/universe.yaml`, `data/constituents.csv` | 100-company research universe, GICS sectors |

In this repo: `docs/prototype/finradar.html` (UI), `docs/UI_SPEC.md`, `docs/DATA_MODEL.md`.
