import type { Condition, Store } from '../types/product';
import type { Insights, MarketDay, Pipeline } from '../types/insights';

/**
 * Demo numbers for the Insights page when VITE_DATA_MODE is not "api".
 * Shapes match GET /api/insights and /api/insights/pipeline; the values are made up.
 */
const DAYS = ['2026-11-13', '2026-11-14', '2026-11-15', '2026-11-16', '2026-11-17', '2026-11-18', '2026-11-19'];
const LATEST = DAYS[DAYS.length - 1];
const p = (model: string, storage_gb: number, condition: Condition = 'new') => ({
  product_key: `${model}-${storage_gb}-${condition}`.toLowerCase().replace(/\s+/g, '-'),
  brand: model.startsWith('Galaxy') ? 'Samsung' : model.startsWith('Redmi') ? 'Xiaomi' : 'Apple', model, storage: storage_gb >= 1024 ? `${storage_gb / 1024}TB` : `${storage_gb}GB`, storage_gb, condition,
});

export function demoInsights(kind: 'phones' | 'laptops' = 'phones'): Insights {
  if (kind === 'laptops') {
    // laptops get the insights that do not assume phones (as the API does); the laptop charts come from the offers
    const d = demoInsights('phones');
    return { ...d, generation_index: null, storage_ladder: null, price_bands: null, color_premium: null, price_moves: [], condition_gap: [], competition: [], brand_summary: [], missing: [] };
  }
  const market_daily: MarketDay[] = DAYS.map((dt, i) => {
    const compared = 12 + (i % 3);
    const noon = 6 + ((i * 5) % 4);
    return {
      dt, amazon_products: 30 + i, noon_products: 26 + (i % 4), amazon_listings: 70 + i * 2, noon_listings: 58 + i,
      compared, noon_cheaper: noon, amazon_cheaper: compared - noon - 1, same_price: 1,
      avg_saving: 4200 - i * 180 + (i % 2) * 300, avg_saving_pct: 5.6 - i * 0.2 + (i % 2) * 0.4,
    };
  });
  const move = (model: string, gb: number, store: Store, before: number, now: number, condition: Condition = 'new') => ({
    ...p(model, gb, condition), platform_key: store, now_dt: LATEST, price_now: now, before_dt: DAYS[0], price_before: before,
    change: now - before, change_pct: Math.round(((now - before) * 1000) / before) / 10,
    min_price: Math.min(now, before) * 0.99, max_price: Math.max(now, before) * 1.01,
    range_pct: Math.round((Math.abs(now - before) / Math.max(now, before)) * 1000) / 10 + 2, days_seen: 7,
  });
  const gens: [string, number][] = [['iPhone 13', 24000], ['iPhone 14', 31000], ['iPhone 15', 41000], ['iPhone 16', 55000], ['iPhone 17', 74000], ['iPhone 18', 112000]];
  const generation_index = DAYS.flatMap((dt, i) =>
    gens.map(([g, b]) => [g, b] as [string, number]).concat([['Galaxy S25', 70000], ['Galaxy A56', 21000], ['Redmi Note 14', 14000]]).flatMap(([generation, base]) => [
      { dt, brand: generation.startsWith('Galaxy') ? 'Samsung' : generation.startsWith('Redmi') ? 'Xiaomi' : 'Apple', generation, condition: 'new' as Condition, avg_price: Math.round(base * (1.04 - i * 0.006)), min_price: Math.round(base * 0.8), products: 6 },
      { dt, brand: generation.startsWith('Galaxy') ? 'Samsung' : generation.startsWith('Redmi') ? 'Xiaomi' : 'Apple', generation, condition: 'refurbished' as Condition, avg_price: Math.round(base * (0.8 - i * 0.004)), min_price: Math.round(base * 0.66), products: 3 },
    ]),
  );
  const ladder = (model: string, steps: [number, number][]) =>
    steps.map(([gb, price], i) => ({
      ...p(model, gb), price, prev_gb: i ? steps[i - 1][0] : null, extra_price: i ? price - steps[i - 1][1] : null,
      price_per_extra_gb: i ? Math.round(((price - steps[i - 1][1]) / (gb - steps[i - 1][0])) * 100) / 100 : null,
    }));
  const gap = (model: string, gb: number, n: number, r: number | null, u: number | null) => ({
    model, storage_gb: gb, new_price: n, refurbished_price: r, used_price: u,
    refurbished_discount_pct: r ? Math.round(((n - r) / n) * 1000) / 10 : null,
    used_discount_pct: u ? Math.round(((n - u) / n) * 1000) / 10 : null,
  });
  const band = (platform_key: Store, b: number, products: number) =>
    ({ platform_key, band: ['< 10K', '10K-20K', '20K-30K', '30K-50K', '50K-80K', '80K +'][b], band_order: b, products });
  const color = (model: string, gb: number, c: string, price: number, cheapest: number) => ({
    ...p(model, gb), color: c, price, cheapest_color_price: cheapest, premium: price - cheapest,
    premium_pct: Math.round(((price - cheapest) / cheapest) * 1000) / 10, colors: 3,
  });
  const comp = (model: string, gb: number, store: Store, listings: number, lo: number, spread: number) => ({
    ...p(model, gb), platform_key: store, listings, min_price: lo, max_price: Math.round(lo / (1 - spread / 100)), spread_pct: spread,
  });
  return {
    stores: [
      { platform_key: 'amazon', platform_name: 'Amazon.eg', offers: 36, dt: LATEST },
      { platform_key: 'noon', platform_name: 'Noon', offers: 29, dt: LATEST },
    ],
    market_daily,
    price_moves: [
      move('iPhone 17 Pro Max', 256, 'noon', 103500, 97756), move('iPhone 16', 128, 'amazon', 66000, 62499),
      move('iPhone 15', 128, 'noon', 45200, 43100), move('iPhone 17', 256, 'amazon', 70999, 69900),
      move('iPhone 14 Pro', 256, 'noon', 52000, 51381, 'refurbished'),
      move('iPhone Air', 256, 'noon', 71999, 74444), move('iPhone 18 Pro Max', 512, 'amazon', 144000, 147500),
      move('iPhone 16 Plus', 128, 'noon', 68999, 69999),
      move('Galaxy S25 Ultra', 512, 'noon', 74999, 69999), move('Galaxy A56', 256, 'amazon', 21999, 20499),
      move('Redmi Note 14 Pro', 256, 'noon', 15999, 16499),
    ],
    generation_index,
    storage_ladder: [
      ...ladder('iPhone 17', [[256, 69900], [512, 84000]]),
      ...ladder('iPhone 17 Pro Max', [[256, 97756], [512, 111999], [1024, 129900], [2048, 158000]]),
      ...ladder('iPhone 16', [[128, 62499], [256, 69500], [512, 81000]]),
      ...ladder('Galaxy S25 Ultra', [[256, 61999], [512, 69999], [1024, 84999]]),
    ],
    condition_gap: [
      gap('iPhone 16 Pro Max', 512, 109000, 88711, 79000), gap('iPhone 15', 128, 43100, 33900, null),
      gap('iPhone 14 Pro', 256, 61000, 51381, 45500), gap('iPhone 16', 128, 62499, 52500, null),
    ],
    price_bands: [band('amazon', 0, 30), band('noon', 0, 34), band('amazon', 1, 41), band('noon', 1, 38), band('amazon', 2, 22),
      band('noon', 2, 19), band('amazon', 3, 14), band('noon', 3, 11), band('amazon', 4, 16), band('noon', 4, 12),
      band('amazon', 5, 15), band('noon', 5, 9)],
    color_premium: [
      color('iPhone 17 Pro Max', 256, 'Cosmic Orange', 101500, 97756), color('iPhone 17 Pro Max', 256, 'Silver', 97756, 97756),
      color('iPhone Air', 256, 'Sky Blue', 76200, 72999), color('iPhone Air', 256, 'Light Gold', 72999, 72999),
      color('iPhone 17', 256, 'Lavender', 71200, 69900), color('iPhone 17', 256, 'Black', 69900, 69900),
    ],
    competition: [
      comp('iPhone 17 Pro Max', 256, 'amazon', 9, 99999, 11.2), comp('iPhone 17 Pro Max', 256, 'noon', 6, 97756, 8.1),
      comp('iPhone 16', 128, 'amazon', 7, 62499, 6.5), comp('iPhone 17', 256, 'noon', 4, 72000, 3.9),
      comp('iPhone Air', 256, 'amazon', 3, 72999, 2.1), comp('iPhone 16e', 256, 'noon', 2, 48999, 1.0),
      comp('iPhone 15', 128, 'amazon', 5, 44100, 5.2), comp('iPhone 18 Pro Max', 512, 'noon', 1, 144840, 0),
    ],
    stock: [
      { platform_key: 'amazon', stock_status: 'in_stock', listings: 61 }, { platform_key: 'amazon', stock_status: 'low_stock', listings: 9 },
      { platform_key: 'amazon', stock_status: 'out_of_stock', listings: 4 }, { platform_key: 'noon', stock_status: 'in_stock', listings: 44 },
      { platform_key: 'noon', stock_status: 'unknown', listings: 15 },
    ],
    brand_summary: [
      ['Samsung', 48, 36, 30, 4999, 18500], ['Apple', 37, 30, 29, 24000, 62000], ['Xiaomi', 31, 22, 24, 4599, 11999],
      ['Oppo', 18, 12, 14, 5999, 14999], ['Honor', 16, 10, 13, 6499, 15999], ['Infinix', 15, 11, 12, 4299, 8999],
      ['Huawei', 12, 8, 10, 5499, 17999], ['Realme', 10, 7, 8, 4899, 9999], ['Vivo', 9, 6, 7, 5299, 10999],
    ].map(([brand, phones, a, n, min, median]) => ({
      brand: brand as string, phones: phones as number, amazon_phones: a as number, noon_phones: n as number,
      amazon_listings: (a as number) * 2, noon_listings: (n as number) * 2, min_price: min as number, avg_price: (median as number) * 1.2,
      median_price: median as number, max_price: (median as number) * 4, on_both: Math.round((phones as number) / 3),
      amazon_cheaper: Math.round((phones as number) / 7), noon_cheaper: Math.round((phones as number) / 3) - Math.round((phones as number) / 7),
      avg_gap: 800,
    })),
    missing: [],
  };
}

export function demoPipeline(): Pipeline {
  return {
    pipeline_daily: DAYS.flatMap((dt, i) => [
      { dt, platform_key: 'amazon' as Store, rows: 70 + i * 2, products: 30 + i, loaded_at: `${dt}T05:41:00` },
      { dt, platform_key: 'noon' as Store, rows: i === 3 ? 0 : 58 + i, products: i === 3 ? 0 : 26 + (i % 4), loaded_at: `${dt}T05:41:00` },
    ]).filter((r) => r.rows > 0),
    quality_daily: DAYS.flatMap((dt, i) => [
      { dt, platform_key: 'amazon' as Store, reason: 'missing_price', rows: 3 + (i % 3) },
      { dt, platform_key: 'noon' as Store, reason: 'missing_storage', rows: 2 + (i % 2) },
      { dt, platform_key: 'amazon' as Store, reason: 'price_out_of_range', rows: i % 2 },
    ]).filter((r) => r.rows > 0),
    runs: DAYS.slice().reverse().map((dt, i) => ({
      run_id: `${dt.replace(/-/g, '')}T053000Z_demo${i}`, run_at: `${dt}T05:30:00`, category: 'mobiles', first_day: dt, last_day: dt, days: 1,
      bronze_rows: 140, cleaned_rows: 136, valid_rows: 130, quarantine_rows: 6, quarantine_rate: 0.044, status: 'ok',
    })),
    missing: [],
  };
}
