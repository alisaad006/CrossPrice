import type { Condition, Offer, ProductGroup, RawOffer, Store } from '../types/product';

/** Same bounds as Silver validation (spark_jobs/silver_validation.py). */
export const MIN_PRICE = 1_000;
export const MAX_PRICE = 500_000;

const STORES: Store[] = ['amazon', 'noon'];

const toStore = (value: unknown): Store | null => {
  const v = typeof value === 'string' ? value.trim().toLowerCase() : '';
  if (v === 'amazon' || v === 'amazon.eg') return 'amazon';
  if (v === 'noon') return 'noon';
  return null;
};

const toNumber = (value: unknown): number | null => {
  if (typeof value === 'number') return Number.isFinite(value) ? value : null;
  if (typeof value === 'string' && value.trim() !== '') {
    const n = Number(value.replace(/[^0-9.]/g, ''));
    return Number.isFinite(n) ? n : null;
  }
  return null;
};

const text = (value: unknown): string | null =>
  typeof value === 'string' && value.trim() ? value.trim() : null;

const isPlaceholderImage = (url: string | null) =>
  !url || /media-placeholder|placeholder|no-image|default-image|\/s\/app\/|\.svg(\?|$)/i.test(url);

/** Use the cleaned Silver value when present; fall back to the title like Silver does. */
export function toCondition(condition: unknown, title: unknown): Condition {
  const c = text(condition)?.toLowerCase();
  if (c === 'refurbished' || c === 'renewed') return 'refurbished';
  if (c === 'used') return 'used';
  if (c === 'new') return 'new';
  const t = typeof title === 'string' ? title.toLowerCase() : '';
  if (/\b(refurbished|renewed)\b/.test(t)) return 'refurbished';
  if (/\b(used|pre-?owned)\b/.test(t)) return 'used';
  return 'new';
}

function toStock(stock: unknown, availability: unknown): Offer['stock'] {
  const s = text(stock)?.toLowerCase();
  if (s === 'in_stock' || s === 'low_stock' || s === 'out_of_stock') return s;
  const a = text(availability)?.toLowerCase() ?? '';
  if (/out of stock|unavailable|sold out/.test(a)) return 'out_of_stock';
  if (/only\s+\d+|\d+\s+left|few left|low stock/.test(a)) return 'low_stock';
  if (/in stock|available/.test(a)) return 'in_stock';
  return 'unknown';
}

/**
 * The comparison key: same model + storage + condition = same product.
 * Color is NOT part of it (same rule as the Gold product_key).
 */
export function productKey(model: string, storage: string | null, condition: Condition): string {
  const slug = (s: string) => s.toLowerCase().trim().replace(/\s+/g, '-').replace(/[^a-z0-9-]/g, '');
  return [slug(model), slug(storage ?? 'unknown'), condition].join('_');
}

export function adaptOffer(raw: RawOffer, index = 0): Offer | null {
  const store = toStore(raw.source);
  if (!store) return null;

  const model = text(raw.model);
  if (!model) return null; // without a model the offer can't be compared

  const storage = text(raw.storage);
  const condition = toCondition(raw.condition, raw.title);
  const price = toNumber(raw.price);
  const validPrice = price !== null && price >= MIN_PRICE && price <= MAX_PRICE ? price : null;
  const image = text(raw.image_url);
  const key = text(raw.product_key) ?? productKey(model, storage, condition);

  return {
    id: `${store}-${text(raw.source_product_id) ?? text(raw.url) ?? index}`,
    store,
    title: text(raw.title) ?? model,
    brand: text(raw.brand) ?? 'Apple',
    model,
    storage,
    color: text(raw.color),
    condition,
    price: validPrice,
    currency: text(raw.currency) ?? 'EGP',
    rating: toNumber(raw.rating),
    stock: toStock(raw.stock_status, raw.availability),
    url: text(raw.url) ?? '',
    imageUrl: isPlaceholderImage(image) ? null : image,
    updatedAt: text(raw.scraped_at) ?? text(raw.dt),
    productKey: key,
  };
}

export function adaptProducts(data: unknown): Offer[] {
  let rows: unknown[] = [];
  if (Array.isArray(data)) rows = data;
  else if (data && typeof data === 'object') {
    const envelope = data as { products?: unknown; offers?: unknown };
    if (Array.isArray(envelope.offers)) rows = envelope.offers;
    else if (Array.isArray(envelope.products)) rows = envelope.products;
  }
  return rows
    .map((row, i) => adaptOffer(row as RawOffer, i))
    .filter((offer): offer is Offer => offer !== null);
}

export function groupOffers(offers: Offer[]): ProductGroup[] {
  const byKey = new Map<string, Offer[]>();
  for (const offer of offers) {
    const list = byKey.get(offer.productKey) ?? [];
    list.push(offer);
    byKey.set(offer.productKey, list);
  }

  return [...byKey.entries()].map(([id, items]) => {
    const priced = items.filter((o) => o.price !== null);
    const byStore: ProductGroup['byStore'] = {};
    for (const store of STORES) {
      const best = priced
        .filter((o) => o.store === store)
        .sort((a, b) => (a.price as number) - (b.price as number))[0];
      if (best) byStore[store] = best;
    }
    const cheapest = [...priced].sort((a, b) => (a.price as number) - (b.price as number))[0] ?? null;
    const onBothStores = Boolean(byStore.amazon && byStore.noon);
    const savings = onBothStores
      ? Math.abs((byStore.amazon!.price as number) - (byStore.noon!.price as number))
      : 0;
    const colors = [...new Set(items.map((o) => o.color).filter((c): c is string => Boolean(c)))];
    const updatedAt = items.map((o) => o.updatedAt).filter(Boolean).sort().at(-1) ?? null;

    return {
      id,
      brand: items[0].brand,
      model: items[0].model,
      storage: items[0].storage,
      condition: items[0].condition,
      colors,
      imageUrl: (cheapest ?? items[0]).imageUrl ?? items.find((o) => o.imageUrl)?.imageUrl ?? null,
      offers: items,
      byStore,
      cheapest,
      onBothStores,
      savings,
      updatedAt,
    };
  });
}
