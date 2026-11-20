import { describe, expect, it } from 'vitest';
import { adaptOffer, adaptProducts, groupOffers, productKey, toCondition } from '../src/lib/adapter';
import type { RawOffer } from '../src/types/product';

const base: RawOffer = {
  source: 'amazon',
  source_product_id: 'B0TEST0001',
  title: 'Apple iPhone 17 256GB Black',
  brand: 'Apple',
  model: 'iPhone 17',
  storage: '256GB',
  color: 'Black',
  condition: 'New',
  price: 69900,
  currency: 'EGP',
  url: 'https://www.amazon.eg/dp/B0TEST0001',
  image_url: 'https://example.com/image.jpg',
  scraped_at: '2026-11-19T01:10:00+02:00',
  rating: 4.7,
  stock_status: 'in_stock',
  quality_flags: [],
};

describe('adaptOffer', () => {
  it('normalizes a valid Amazon offer', () => {
    const o = adaptOffer(base)!;
    expect(o.store).toBe('amazon');
    expect(o.price).toBe(69900);
    expect(o.condition).toBe('new');
    expect(o.stock).toBe('in_stock');
    expect(o.id).toBe('amazon-B0TEST0001');
  });

  it('rejects unknown sources and offers without a model', () => {
    expect(adaptOffer({ ...base, source: 'jumia' })).toBeNull();
    expect(adaptOffer({ ...base, model: null })).toBeNull();
  });

  it('handles missing or broken prices', () => {
    expect(adaptOffer({ ...base, price: 'bad' })!.price).toBeNull();
    expect(adaptOffer({ ...base, price: null })!.price).toBeNull();
    expect(adaptOffer({ ...base, price: '69,900.00' })!.price).toBe(69900);
  });

  it('drops prices outside the Silver bounds (1,000 - 500,000 EGP)', () => {
    expect(adaptOffer({ ...base, price: 117 })!.price).toBeNull();
    expect(adaptOffer({ ...base, price: 600000 })!.price).toBeNull();
    expect(adaptOffer({ ...base, price: 175113 })!.price).toBe(175113);
  });

  it('removes placeholder images', () => {
    expect(adaptOffer({ ...base, image_url: 'https://f.nooncdn.com/media-placeholder.svg' })!.imageUrl).toBeNull();
  });
});

describe('toCondition', () => {
  it('prefers the cleaned condition field', () => {
    expect(toCondition('Refurbished', 'Apple iPhone 14 Pro')).toBe('refurbished');
  });
  it('falls back to the title like Silver', () => {
    expect(toCondition(null, 'Apple iPhone 14 Pro (Renewed)')).toBe('refurbished');
    expect(toCondition(null, 'Apple iPhone 17 256GB')).toBe('new');
    // "new" inside another word must not decide anything
    expect(toCondition(null, 'Apple iPhone 16 Pre-owned renewal')).toBe('used');
  });
});

describe('adaptProducts', () => {
  it('accepts an array, { offers } or { products }', () => {
    expect(adaptProducts([base])).toHaveLength(1);
    expect(adaptProducts({ offers: [base] })).toHaveLength(1);
    expect(adaptProducts({ products: [base] })).toHaveLength(1);
    expect(adaptProducts({ wrong: true })).toEqual([]);
  });
});

describe('groupOffers', () => {
  it('matches the same phone across stores even when the color differs', () => {
    const groups = groupOffers(adaptProducts([base, { ...base, source: 'noon', source_product_id: 'N1', color: 'Lavender', price: 72000 }]));
    expect(groups).toHaveLength(1);
    expect(groups[0].onBothStores).toBe(true);
    expect(groups[0].savings).toBe(2100);
    expect(groups[0].cheapest?.store).toBe('amazon');
    expect(groups[0].colors).toEqual(['Black', 'Lavender']);
    expect(groups[0].id).toBe(productKey('iPhone 17', '256GB', 'new'));
  });

  it('keeps new and refurbished apart', () => {
    const groups = groupOffers(adaptProducts([base, { ...base, source: 'noon', source_product_id: 'N2', condition: 'Refurbished', price: 55000 }]));
    expect(groups).toHaveLength(2);
    expect(groups.every((g) => g.savings === 0)).toBe(true);
  });

  it('compares the cheapest offer of each store, not two offers from the same store', () => {
    const groups = groupOffers(adaptProducts([
      base,
      { ...base, source_product_id: 'B0TEST0002', price: 75000 },
      { ...base, source: 'noon', source_product_id: 'N3', price: 72000 },
    ]));
    expect(groups[0].byStore.amazon?.price).toBe(69900);
    expect(groups[0].savings).toBe(2100);
  });

  it('shows no saving when only one store has a price', () => {
    const groups = groupOffers(adaptProducts([base, { ...base, source: 'noon', source_product_id: 'N4', price: null }]));
    expect(groups[0].onBothStores).toBe(false);
    expect(groups[0].savings).toBe(0);
  });

  it('uses the backend product_key when the API sends one', () => {
    const groups = groupOffers(adaptProducts([{ ...base, product_key: 'a1b2c3d4e5f60718' }]));
    expect(groups[0].id).toBe('a1b2c3d4e5f60718');
  });
});
