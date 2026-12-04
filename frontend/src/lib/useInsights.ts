import { useEffect, useState } from 'react';
import { productProvider } from './api';
import type { Insights } from '../types/insights';
import type { Kind } from './kind';

const cache: Partial<Record<Kind, Promise<Insights>>> = {};

/** /api/insights[?category=laptops], fetched once per page load per category and shared (home page, Insights). */
export function useInsights(kind: Kind = 'phones'): Insights | null {
  const [data, setData] = useState<Insights | null>(null);
  useEffect(() => {
    let alive = true;
    setData(null);
    const p = (cache[kind] ??= productProvider.getInsights(kind));
    p.then((d) => { if (alive) setData(d); }).catch(() => { delete cache[kind]; });
    return () => { alive = false; };
  }, [kind]);
  return data;
}
