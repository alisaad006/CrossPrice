import { useEffect, useMemo, useState } from 'react';
import { groupOffers } from './adapter';
import { isApiMode, productProvider } from './api';
import type { Offer, ProductGroup } from '../types/product';

/** Laptops are loaded the first time a laptops page opens (the home page does not pay for them), then kept. */
let cache: Offer[] | null = null;
let pending: Promise<Offer[]> | null = null;

export function useLaptops(): { groups: ProductGroup[]; loading: boolean; failed: boolean } {
  const [offers, setOffers] = useState<Offer[] | null>(cache);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (cache) return undefined;
    let alive = true;
    pending ??= productProvider.getOffers('laptops');
    pending
      .then((data) => {
        cache = data;
        if (alive) setOffers(data);
      })
      .catch((e) => {
        pending = null;          // the next visit tries again
        if (isApiMode) console.error('[CrossPrice] could not load laptops:', e);
        if (alive) setFailed(true);
      });
    return () => {
      alive = false;
    };
  }, []);
  const groups = useMemo(() => groupOffers(offers ?? []), [offers]);
  return { groups, loading: offers == null && !failed, failed };
}
