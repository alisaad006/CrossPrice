import { usePageTitle } from '../lib/usePageTitle';
import { useEffect, useMemo, useRef, useState } from 'react';
import { FunnelSimpleIcon, XIcon } from '@phosphor-icons/react';
import { Link, useSearchParams } from 'react-router-dom';
import { Pagination } from '../components/Pagination';
import { ProductCard, ProductCardSkeleton } from '../components/ProductCard';
import { SearchBar } from '../components/SearchBar';
import type { ProductGroup, Store } from '../types/product';

type Sort = 'lowest' | 'highest' | 'saving' | 'name';
/** Budget ranges (EGP, lowest price of the phone). */
const BUDGETS: [string, string, number, number][] = [
  ['all', 'Any', 0, Infinity], ['u10', 'Under 10K', 0, 10000], ['10-20', '10K to 20K', 10000, 20000],
  ['20-35', '20K to 35K', 20000, 35000], ['35-60', '35K to 60K', 35000, 60000], ['60+', '60K +', 60000, Infinity],
];
const gbOf = (s: string | null) => (s ? parseFloat(s) * (s.endsWith('TB') ? 1024 : 1) : 0);

const CONDITIONS: [string, string][] = [['all', 'All'], ['new', 'New'], ['refurbished', 'Refurbished'], ['used', 'Used']];
const STORES_AT = [['all', 'Any store'], ['amazon', 'Amazon.eg'], ['noon', 'Noon']] as const;
const SORTS: Sort[] = ['lowest', 'highest', 'saving', 'name'];
/** Phones per page: only these cards (and their photos) are drawn, so the page stays light. */
export const PER_PAGE = 12;

export function Phones({ groups, loading }: { groups: ProductGroup[]; loading: boolean }) {
  usePageTitle('All phones');
  // Every filter lives in the URL, so a refresh, the back button or a shared link keeps it.
  const [params, setParams] = useSearchParams();
  const q = params.get('q') ?? '';
  const get = (k: string) => params.get(k) ?? 'all';
  const condition = get('condition');
  const brand = get('brand');
  const budget = get('budget');
  const storage = get('storage');
  const cheapestAt = get('at') as 'all' | Store;
  const sort = (SORTS.includes(params.get('sort') as Sort) ? params.get('sort') : 'lowest') as Sort;
  const set = (k: string, v: string, fallback = 'all') =>
    setParams((prev) => {
      const next = new URLSearchParams(prev);
      if (v === fallback) next.delete(k); else next.set(k, v);
      next.delete('page');          // a new filter or sort starts again on page 1
      return next;
    }, { replace: true });
  const setBrand = (v: string) => set('brand', v);
  const setBudget = (v: string) => set('budget', v);
  const setCondition = (v: string) => set('condition', v);
  const setStorage = (v: string) => set('storage', v);
  const setCheapestAt = (v: string) => set('at', v);
  const setSort = (v: Sort) => set('sort', v, 'lowest');
  const active = ['brand', 'budget', 'condition', 'storage', 'at'].filter((k) => params.has(k)).length;

  const [sheet, setSheet] = useState(false);   // the filter sheet on phones
  useEffect(() => {
    if (!sheet) return;
    const close = (e: KeyboardEvent) => { if (e.key === 'Escape') setSheet(false); };
    document.body.style.overflow = 'hidden';
    window.addEventListener('keydown', close);
    return () => { document.body.style.overflow = ''; window.removeEventListener('keydown', close); };
  }, [sheet]);

  const reset = () =>
    setParams((prev) => {
      const next = new URLSearchParams();
      const keep = ['sort'];      // the search words go too: "No phones match" is often the search itself
      for (const k of keep) { const v = prev.get(k); if (v) next.set(k, v); }
      return next;
    }, { replace: true });

  /** Options that are really in today's data, with how many phones each has. Empty ones are hidden. */
  const brands = useMemo(() => {
    const n = new Map<string, number>();
    for (const g of groups) n.set(g.brand, (n.get(g.brand) ?? 0) + 1);
    return [...n.entries()].sort((a, b) => b[1] - a[1]);
  }, [groups]);
  const storages = useMemo(
    () => ['all', ...[...new Set(groups.map((g) => g.storage).filter((x): x is string => !!x))].sort((a, b) => gbOf(a) - gbOf(b))],
    [groups],
  );
  const conditionCount = (v: string) => groups.filter((g) => g.condition === v).length;
  const budgetCount = (lo: number, hi: number) =>
    groups.filter((g) => g.cheapest?.price != null && g.cheapest.price >= lo && g.cheapest.price < hi).length;
  const conditions = CONDITIONS.filter(([v]) => v === 'all' || v === condition || loading || conditionCount(v) > 0);
  const budgets = BUDGETS.filter(([v, , lo, hi]) => v === 'all' || v === budget || loading || budgetCount(lo, hi) > 0);

  const filtered = useMemo(() => {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    const price = (g: ProductGroup) => g.cheapest?.price ?? Infinity;
    const [, , lo, hi] = BUDGETS.find((b) => b[0] === budget) ?? BUDGETS[0];
    return groups
      .filter((g) => {
        const haystack = `${g.brand} ${g.model} ${g.storage ?? ''} ${g.colors.join(' ')}`.toLowerCase();
        const p = g.cheapest?.price;
        return (
          words.every((w) => haystack.includes(w)) &&
          (brand === 'all' || g.brand === brand) &&
          (budget === 'all' || (p != null && p >= lo && p < hi)) &&
          (storage === 'all' || g.storage === storage) &&
          (condition === 'all' || g.condition === condition) &&
          (cheapestAt === 'all' || g.cheapest?.store === cheapestAt)
        );
      })
      .sort((a, b) =>
        sort === 'highest'
          ? (b.cheapest?.price ?? 0) - (a.cheapest?.price ?? 0)
          : sort === 'saving'
            ? b.savings - a.savings
            : sort === 'name'
              ? a.model.localeCompare(b.model, 'en', { numeric: true })
              : price(a) - price(b),
      );
  }, [groups, q, brand, budget, storage, condition, cheapestAt, sort]);

  const pages = Math.max(1, Math.ceil(filtered.length / PER_PAGE));
  const asked = parseInt(params.get('page') ?? '1', 10);
  const page = Math.min(Math.max(Number.isFinite(asked) ? asked : 1, 1), pages);
  const shown = filtered.slice((page - 1) * PER_PAGE, page * PER_PAGE);
  const top = useRef<HTMLElement>(null);
  const goTo = (p: number) => {
    setParams((prev) => {
      const next = new URLSearchParams(prev);
      if (p <= 1) next.delete('page'); else next.set('page', String(p));
      return next;
    });                             // not replace: the back button returns to the page before
    top.current?.scrollIntoView?.({ behavior: 'smooth', block: 'start' });   // back to the first card
  };
  const from = (page - 1) * PER_PAGE + 1;
  const count = filtered.length <= PER_PAGE
    ? `${filtered.length} ${filtered.length === 1 ? 'phone' : 'phones'}`
    : `${from}–${from + shown.length - 1} of ${filtered.length} phones`;

  const chip = (active: boolean) => (active ? 'filter-chip active' : 'filter-chip');

  return (
    <div className="container page">
      <div className="page-head">
        <div>
          <nav aria-label="Breadcrumb"><small className="breadcrumb"><Link to="/">Home</Link> / <span aria-current="page">Phones</span></small></nav>
          <h1>All phones</h1>
          <p>{brands.length || 'Nine'} {brands.length === 1 ? 'brand' : 'brands'}, both stores, cheapest first.</p>
        </div>
        <SearchBar initial={q} />
      </div>

      <div className="catalog-layout">
        {sheet && <button type="button" className="sheet-backdrop" aria-label="Close filters" onClick={() => setSheet(false)} />}
        <aside id="phone-filters" className={sheet ? 'filters open' : 'filters'} aria-label="Filters">
          <div className="filter-head">
            <h2>Filters</h2>
            <span className="filter-head-actions">
              {active > 0 && <button type="button" onClick={reset}>Reset</button>}
              <button type="button" className="sheet-close" aria-label="Close filters" onClick={() => setSheet(false)}><XIcon size={20} /></button>
            </span>
          </div>
          <fieldset>
            <legend>Brand</legend>
            <button type="button" className={chip(brand === 'all')} aria-pressed={brand === 'all'} onClick={() => setBrand('all')}>All</button>
            {brands.map(([b, n]) => (
              <button type="button" key={b} className={chip(brand === b)} aria-pressed={brand === b} onClick={() => setBrand(b)}>
                {b} <small className="chip-count">{n}</small>
              </button>
            ))}
          </fieldset>
          <fieldset>
            <legend>Budget</legend>
            {budgets.map(([v, label, lo, hi]) => (
              <button type="button" key={v} className={chip(budget === v)} aria-pressed={budget === v} onClick={() => setBudget(v)}>
                {label}{v !== 'all' && !loading && <small className="chip-count">{budgetCount(lo, hi)}</small>}
              </button>
            ))}
          </fieldset>
          <fieldset>
            <legend>Condition</legend>
            {conditions.map(([v, label]) => (
              <button type="button" key={v} className={chip(condition === v)} aria-pressed={condition === v} onClick={() => setCondition(v)}>
                {label}{v !== 'all' && !loading && <small className="chip-count">{conditionCount(v)}</small>}
              </button>
            ))}
          </fieldset>
          <fieldset>
            <legend>Storage</legend>
            {storages.map((v) => (
              <button type="button" key={v} className={chip(storage === v)} aria-pressed={storage === v} onClick={() => setStorage(v)}>
                {v === 'all' ? 'Any' : v}
              </button>
            ))}
          </fieldset>
          <fieldset>
            <legend>Cheapest at</legend>
            {STORES_AT.map(([v, label]) => (
              <button type="button" key={v} className={chip(cheapestAt === v)} aria-pressed={cheapestAt === v} onClick={() => setCheapestAt(v)}>
                {label}
              </button>
            ))}
          </fieldset>
          <button type="button" className="button primary sheet-done" onClick={() => setSheet(false)}>
            Show {filtered.length} {filtered.length === 1 ? 'phone' : 'phones'}
          </button>
        </aside>

        <section className="catalog" aria-label="Results" ref={top}>
          <div className="catalog-toolbar">
            <span aria-live="polite">{loading ? 'Loading phones…' : count}</span>
            <button type="button" className="button secondary small filters-toggle" aria-expanded={sheet} aria-controls="phone-filters" onClick={() => setSheet(true)}>
              <FunnelSimpleIcon size={16} /> Filters{active > 0 && <b className="filters-count">{active}</b>}
            </button>
            <label>
              Sort
              <select value={sort} onChange={(e) => setSort(e.target.value as Sort)}>
                <option value="lowest">Lowest price</option>
                <option value="highest">Highest price</option>
                <option value="saving">Biggest saving</option>
                <option value="name">Name</option>
              </select>
            </label>
          </div>
          {loading ? (
            <div className="product-grid" aria-busy="true">
              {Array.from({ length: PER_PAGE }, (_, i) => <ProductCardSkeleton key={i} />)}
            </div>
          ) : filtered.length ? (
            <>
              <div className="product-grid">{shown.map((g) => <ProductCard key={g.id} group={g} />)}</div>
              <Pagination page={page} total={pages} onPage={goTo} />
            </>
          ) : (
            <div className="empty-state">
              <h3>{q ? `No phones match “${q}”` : 'No phones match your filters'}</h3>
              <p>Try a shorter search, another storage size, or reset the filters.</p>
              <button className="button primary" type="button" onClick={reset}>{q ? 'Clear search and filters' : 'Reset filters'}</button>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
