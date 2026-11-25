import { useEffect, useState } from 'react';
import { productProvider } from './api';
import type { Insights } from '../types/insights';

let cache: Promise<Insights> | null = null;

/** /api/insights, fetched once per page load and shared (home hero, benefits and the market strip). */
export function useInsights(): Insights | null {
  const [data, setData] = useState<Insights | null>(null);
  useEffect(() => {
    let alive = true;
    cache ??= productProvider.getInsights();
    cache.then((d) => { if (alive) setData(d); }).catch(() => { cache = null; });
    return () => { alive = false; };
  }, []);
  return data;
}
