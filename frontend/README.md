# CrossPrice Frontend

React 19 + TypeScript + Vite. Pages: Home, All phones, Compare, Product, About (FAQ, contact, legal), 404. Light and dark mode (saved per browser).

## Run
```bash
npm install          # Node 20+
cp .env.example .env # VITE_DATA_MODE=mock by default
npm run dev
```

## Checks
```bash
npm test             # unit tests (adapter: matching, savings, prices, condition)
npm run build        # type-check + production build
npm run test:e2e     # browser smoke tests (needs: npx playwright install chromium)
```

## Data
- The browser only talks to the CrossPrice API, never to MinIO or Trino.
- `VITE_DATA_MODE=mock` uses `src/lib/mockData.ts` (same shape as the API, prices from the 19 Nov 2026 run; Amazon.eg prices other than iPhone 17 are placeholders).
- `VITE_DATA_MODE=api` + `VITE_API_BASE_URL` switches to the live API. All calls are in `src/lib/api.ts`:

| Call | Expected response |
| --- | --- |
| `GET /offers` | array (or `{ "offers": [...] }`) of offers with the Silver/Gold field names: `source`, `source_product_id`, `title`, `brand`, `model`, `storage`, `color`, `condition`, `price`, `currency`, `rating`, `stock_status`, `url`, `image_url`, `scraped_at`, optional `product_key` |
| `GET /products/{id}/history?days=30` | `[{ "date": "19 Nov", "amazon": 69900, "noon": 72000 }]` (null when a store had no price that day) |
| `GET /health` | `{ "status": "ok" }` |

These paths must match `docs/api_contract.md` in the main repo; change both together.

## Matching rule (same as the Gold layer)
Two offers are the same product when **model + storage + condition** match. Color is ignored. When the API sends `product_key` (from Gold), the frontend uses it as the product id. Savings = difference between the cheapest Amazon.eg offer and the cheapest Noon offer, only when both stores have a price. Prices outside 1,000–500,000 EGP are ignored (same bounds as Silver).

## Still to do
- Real text for the Privacy policy and Terms of use sections in `src/pages/About.tsx`.
- Contact form: send to an API endpoint when one exists (now shows a thank-you message only).
