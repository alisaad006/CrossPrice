import { useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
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

export function Phones({ groups, loading }: { groups: ProductGroup[]; loading: boolean }) {
  const [params] = useSearchParams();
  const q = params.get('q') ?? '';
  const [condition, setCondition] = useState(params.get('condition') ?? 'all');
  const [brand, setBrand] = useState(params.get('brand') ?? 'all');
  const [budget, setBudget] = useState('all');
  const [storage, setStorage] = useState('all');
  const [cheapestAt, setCheapestAt] = useState<'all' | Store>('all');
  const [sort, setSort] = useState<Sort>('lowest');

  const reset = () => {
    setCondition('all');
    setBrand('all');
    setBudget('all');
    setStorage('all');
    setCheapestAt('all');
  };

  /** Brands and storage sizes that are really in the data, with how many phones each has. */
  const brands = useMemo(() => {
    const n = new Map<string, number>();
    for (const g of groups) n.set(g.brand, (n.get(g.brand) ?? 0) + 1);
    return [...n.entries()].sort((a, b) => b[1] - a[1]);
  }, [groups]);
  const storages = useMemo(
    () => ['all', ...[...new Set(groups.map((g) => g.storage).filter((x): x is string => !!x))].sort((a, b) => gbOf(a) - gbOf(b))],
    [groups],
  );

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

  const chip = (active: boolean) => (active ? 'filter-chip active' : 'filter-chip');

  return (
    <div className="container page">
      <div className="page-head">
        <div>
          <small className="breadcrumb">Home / Phones</small>
          <h1>All phones</h1>
          <p>Every phone on Amazon.eg and Noon from {brands.length || 'nine'} brands, with the store that sells it cheapest.</p>
        </div>
        <SearchBar initial={q} />
      </div>

      <div className="catalog-layout">
        <aside className="filters" aria-label="Filters">
          <div className="filter-head">
            <h3>Filters</h3>
            <button type="button" onClick={reset}>Reset</button>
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
            {BUDGETS.map(([v, label]) => (
              <button type="button" key={v} className={chip(budget === v)} aria-pressed={budget === v} onClick={() => setBudget(v)}>
                {label}
              </button>
            ))}
          </fieldset>
          <fieldset>
            <legend>Condition</legend>
            {[['all', 'All'], ['new', 'New'], ['refurbished', 'Refurbished'], ['used', 'Used']].map(([v, label]) => (
              <button type="button" key={v} className={chip(condition === v)} aria-pressed={condition === v} onClick={() => setCondition(v)}>
                {label}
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
            {([['all', 'Any store'], ['amazon', 'Amazon.eg'], ['noon', 'Noon']] as const).map(([v, label]) => (
              <button type="button" key={v} className={chip(cheapestAt === v)} aria-pressed={cheapestAt === v} onClick={() => setCheapestAt(v)}>
                {label}
              </button>
            ))}
          </fieldset>
        </aside>

        <section className="catalog" aria-label="Results">
          <div className="catalog-toolbar">
            <span aria-live="polite">{loading ? 'Loading phones…' : `${filtered.length} ${filtered.length === 1 ? 'phone' : 'phones'}`}</span>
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
              {Array.from({ length: 6 }, (_, i) => <ProductCardSkeleton key={i} />)}
            </div>
          ) : filtered.length ? (
            <div className="product-grid">{filtered.map((g) => <ProductCard key={g.id} group={g} />)}</div>
          ) : (
            <div className="empty-state">
              <h3>{q ? `No phones match “${q}”` : 'No phones match your filters'}</h3>
              <p>Try a shorter search, another storage size, or reset the filters.</p>
              <button className="button primary" type="button" onClick={reset}>Reset filters</button>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
