# API conventions (frontend side)

- Base URL `/api` (Vite proxies to the backend). Auth: `Authorization: Bearer <access>`;
  refresh on 401 is handled in `src/api/client.ts`.
- One module per backend app: `src/api/market.ts`, `src/api/portfolios.ts`, … each
  exporting typed functions (`listInstruments(params): Promise<Page<Instrument>>`).
- Paginated responses: `{ count, next, previous, results }` (DRF PageNumberPagination,
  `page`, `page_size`).
- Errors: `{ error: string, fields?: Record<string, string[]> }`. Show `error` to the
  user; map `fields` to form controls.
- Long computations (proposals, analysis) are asynchronous: `POST` returns
  `{ id, status: "queued" }`; poll `GET /.../{id}/` until `ready | failed | stale`.
  Send `Idempotency-Key` (uuid) on POSTs that create computations or decisions.
- As-of date is a query parameter `as_of=YYYY-MM-DD` taken from `usePortfolioStore`.
- Софія: `POST /api/assistant/sessions/{id}/messages/` with `text`; response streams
  Server-Sent Events (`event: token`, `event: citation`, `event: done`).
