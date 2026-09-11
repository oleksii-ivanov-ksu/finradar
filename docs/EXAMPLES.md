# Приклади для додатків дисертації

Скріншоти (`docs/screenshots/`) зроблено на демо-портфелі 12.09.2026 з живими даними FMP
та поглядами, згенерованими одностадійним конвеєром (google/gemini-2.5-flash через
OpenRouter).

| Файл | Що показує | Підрозділ дисертації |
|---|---|---|
| `01_overview.jpg` | Огляд портфеля: KPI, портфель проти S&P 500, стан портфеля, «Потребує уваги» | 3.3 модулі, 3.4 пояснення |
| `02_optimize.jpg` | Оптимізація: параметри з профілю, очікуваний ефект, таблиця змін часток | 3.3 обмеження, 3.4 |
| `03_chain.jpg` | Розгорнутий ланцюжок «частка ← погляд ← цитати» з результатом перевірки цитат | 2.6 трасованість, 3.4 |
| `04_company.jpg` | Сторінка компанії: останній звіт, факти з дослівними цитатами, історія сигналів | 3.2 інтеграція з ринками |
| `05_report.jpg` | Друкований звіт (експорт у PDF) | Додатки |
| `06_sofia.jpg` | Софія: відповідь із нумерованими джерелами | 3.1 антропоморфна взаємодія |
| `07_calendar.jpg` | Календар: звіти, дивіденди, макроподії | 3.3 |

## Приклад ланцюжка пояснення (NVDA, 10-Q від 26.08.2026)

частка 15,0 % (ліміт профілю) ← погляд +150 бп, впевненість висока ← множник ×2,0 ←
цитати (3/3 підтверджено дослівно):

- “Data Center revenue was $89.0 billion, up 117% from a year ago and up 18% sequentially…”
- “Our next-generation Data Center architecture, Vera Rubin, began production shipments…”
- “We have significantly increased our supply and capacity commitments from $119 billion…”

Джерело: https://www.sec.gov (EDGAR, посилання зберігається в `Filing.index_url`).

## Відтворення

```bash
make up && make seed
make import-corpus ARGS="--tickers AOS AMZN"          # гібрид: корпус 2006–2025
docker compose exec backend python manage.py import_research_views --tickers AOS AMZN
# демо-вхід у UI → Оптимізація → «Розрахувати нові ваги» → Звіт → «Зберегти як PDF»
docker compose exec backend python manage.py export_research_events --out /tmp/events.csv
```
