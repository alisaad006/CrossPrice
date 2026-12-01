/** A few demo laptops for mock mode (no API). Same shape as GET /api/offers?category=laptops. */
import type { RawOffer } from '../types/product';

const L = (key: string, brand: string, model: string, storage: string, amazon: number | null, noon: number | null,
  color = 'Grey'): RawOffer[] => {
  const one = (source: string, price: number) => ({
    product_key: key, source, source_product_id: `${source}-${key}`, title: `${brand} ${model} ${storage}`, brand, model,
    storage, storage_gb: parseInt(storage, 10) * (storage.endsWith('TB') ? 1024 : 1), color, condition: 'new', price,
    currency: 'EGP', stock_status: 'in_stock', url: source === 'amazon' ? 'https://www.amazon.eg/' : 'https://www.noon.com/egypt-en/',
    image_url: null, dt: '2026-11-30',
  }) as RawOffer;
  return [...(amazon ? [one('amazon', amazon)] : []), ...(noon ? [one('noon', noon)] : [])];
};

export const demoLaptops: RawOffer[] = [
  ...L('a1b2c3d4e5f60001', 'Lenovo', 'IdeaPad Slim 3 i5-13420H 16GB', '512GB', 31999, 30499),
  ...L('a1b2c3d4e5f60002', 'HP', '15 Ryzen 5 7520U 8GB', '512GB', 21499, 22999, 'Silver'),
  ...L('a1b2c3d4e5f60003', 'Dell', 'Vostro 3520 i7-1255U 16GB', '512GB', 38500, null, 'Black'),
  ...L('a1b2c3d4e5f60004', 'Apple', 'MacBook Air 13 M4 16GB', '256GB', 57999, 55900, 'Midnight'),
  ...L('a1b2c3d4e5f60005', 'ASUS', 'TUF Gaming F15 i7-13620H RTX 4060 16GB', '1TB', 62999, 60500),
  ...L('a1b2c3d4e5f60006', 'Acer', 'Aspire 7 i5-12450H RTX 3050 16GB', '512GB', null, 36999, 'Black'),
];
