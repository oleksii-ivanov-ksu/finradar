# Component inventory (from the prototype)

Labels below are the prototype's Ukrainian ones; the app renders them via vue-i18n keys (EN default, UK).

| Component | Purpose | Used on |
|---|---|---|
| `AppLayout` | topbar (brand, portfolio select, as-of chip, Софія button, bell, avatar) + 7-item nav | all |
| `PageHeader` | pretitle + title + actions slot | every page |
| `KpiCard` | value, trend badge, note (`.kpi`) | Портфель/Огляд, Операції, Компанія |
| `SegmentedControl` | pill toggles (benchmark, period, sentiment filter) | charts, screener |
| `SubNav` | tabs inside a page (Огляд · Позиції · Аналіз · Оптимізація) | Портфель, Компанія |
| `InfoTip` | ⓘ tooltip (hover, focus, click; `text`, optional `title`, `align`) — use instead of long explanatory paragraphs in cards | metrics, table headers |
| `ViewBadge` | `±N бп` + confidence badge, tooltip with filing | tables, cards |
| `SentimentBadge` | 5-level tone (+2..−2) with word + colour | Аналіз, Скринер, Компанія |
| `FactCard` | fact type (прогноз/ризик/подія) + text + verbatim quote with `<mark>` + EDGAR link | Компанія, звіти |
| `TraceChain` | «частка ← погляд ← факти ← цитати» visual chain | Оптимізація, Софія |
| `DataTable` | sortable columns, tfoot, loading/empty/error, row link | everywhere |
| `WeightsDiffTable` | Погляд · Статус · Рівні · Пропоновані · Δ п.п. | Оптимізація |
| `ApexChart` | wrapper around vue3-apexcharts with Tabler colours | area/donut/scatter/bar/combo |
| `TradingViewChart` | embed script per symbol | Компанія/Огляд |
| `SofiaPanel` | right offcanvas, messages, sources line, input | global |
| `OperationModal` | date/type/asset/qty/price form with validation | Операції, Компанія |
| `SelectionBar` | floating «Вибрано: N · До оптимізації →» | Скринер |
| `Toast` | transient confirmation | global |
| `EmptyState` | Tabler `.empty` with action slot | everywhere |

Colours (Tabler tokens): primary `#206bc4`, green `#2fb344`, red `#d63939`, orange
`#f76707`, yellow `#f59f00`, azure `#4299e1`, purple `#ae3ec9` (Софія), teal `#0ca678`.
