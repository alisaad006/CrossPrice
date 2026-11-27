import type { PricePoint, RawOffer } from '../types/product';

/**
 * Development fixtures in the same shape the API returns.
 * Noon prices and the Amazon.eg iPhone 17 price are from the 19 Nov 2026 run;
 * the other Amazon.eg prices are placeholders until the API is connected.
 * Used only when VITE_DATA_MODE is not "api".
 */
const DT = '2026-11-19';
const AT = '2026-11-19T01:10:00+02:00';

const offer = (
  source: 'amazon' | 'noon',
  model: string,
  storage: string,
  color: string,
  price: number,
  condition = 'New',
  rating: number | null = 4.6,
): RawOffer => ({
  source,
  source_product_id: `${source}-${model}-${storage}-${color}-${condition}`.toLowerCase().replace(/\s+/g, '-'),
  title: `Apple ${model} ${storage} ${color}${condition === 'Refurbished' ? ' (Renewed)' : ''}`,
  brand: 'Apple',
  model,
  storage,
  storage_gb: storage.endsWith('TB') ? parseInt(storage, 10) * 1024 : parseInt(storage, 10),
  color,
  condition,
  price,
  currency: 'EGP',
  rating,
  stock_status: 'in_stock',
  // demo data has no real listing, so open the store's search for this exact phone (not the store's home page)
  url: source === 'amazon'
    ? `https://www.amazon.eg/s?k=${encodeURIComponent(`Apple ${model} ${storage}`)}`
    : `https://www.noon.com/egypt-en/search/?q=${encodeURIComponent(`Apple ${model} ${storage}`)}`,
  image_url: null,
  scraped_at: AT,
  dt: DT,
  quality_flags: [],
});

export const demoOffers: RawOffer[] = [
  offer('amazon', 'iPhone 17', '256GB', 'Black', 69900, 'New', 4.7),
  offer('noon', 'iPhone 17', '256GB', 'Lavender', 72000),
  offer('amazon', 'iPhone 18 Pro Max', '512GB', 'Glacier', 147500),
  offer('noon', 'iPhone 18 Pro Max', '512GB', 'Glacier', 144840),
  offer('amazon', 'iPhone 17 Pro Max', '256GB', 'Cosmic Orange', 99999),
  offer('noon', 'iPhone 17 Pro Max', '256GB', 'Cosmic Orange', 97756),
  offer('amazon', 'iPhone Air', '256GB', 'Light Gold', 72999),
  offer('noon', 'iPhone Air', '256GB', 'Light Gold', 74444),
  offer('amazon', 'iPhone 16e', '256GB', 'Black', 49999),
  offer('noon', 'iPhone 16e', '256GB', 'Black', 48999),
  offer('amazon', 'iPhone 16', '128GB', 'White', 62499),
  offer('noon', 'iPhone 16', '128GB', 'White', 63182),
  offer('noon', 'iPhone 16 Plus', '128GB', 'White', 69999),
  offer('noon', 'iPhone 18 Pro Max', '1TB', 'Burgundy', 175113),
  offer('noon', 'iPhone 16 Pro Max', '512GB', 'Desert Titanium', 88711, 'Refurbished', 4.3),
  offer('noon', 'iPhone 14 Pro', '256GB', 'Space Black', 51381, 'Refurbished', 4.2),
  offer('noon', 'iPhone 13', '128GB', 'Blue', 31581, 'Refurbished', 4.1),
];

/** Price history per product id (see productKey in adapter.ts). Products without an entry show no chart. */
export const demoHistory: Record<string, PricePoint[]> = {
  'iphone-17_256gb_new': [
    { date: '24 Oct', amazon: 70999, noon: 72900 },
    { date: '31 Oct', amazon: 70999, noon: 72900 },
    { date: '7 Nov', amazon: 70800, noon: 72700 },
    { date: '12 Nov', amazon: 70500, noon: 72500 },
    { date: '16 Nov', amazon: 70500, noon: 72500 },
    { date: '19 Nov', amazon: 69900, noon: 72000 },
  ],
};
