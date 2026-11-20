import { useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { ProductCard, ProductCardSkeleton } from '../components/ProductCard';
import { SearchBar } from '../components/SearchBar';
import type { ProductGroup, Store } from '../types/product';

type Sort = 'lowest' | 'highest' | 'saving' | 'name';
const STORAGES = ['all', '128GB', '256GB', '512GB', '1TB'];

export function Phones({ groups, loading }: { groups: ProductGroup[]; loading: boolean }) {
  const [params] = useSearchParams();
  const q = params.get('q') ?? '';
  const [condition, setCondition] = useState(params.get('condition') ?? 'all');
  const [storage, setStorage] = useState('all');
  const [cheapestAt, setCheapestAt] = useState<'all' | Store>('all');
  const [sort, setSort] = useState<Sort>('lowest');

  const reset = () => {
    setCondition('all');
    setStorage('all');
    setCheapestAt('all');
  };

  const filtered = useMemo(() => {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    const price = (g: ProductGroup) => g.cheapest?.price ?? Infinity;
    return groups
      .filter((g) => {
        const haystack = `${g.model} ${g.storage ?? ''} ${g.colors.join(' ')}`.toLowerCase();
        return (
          words.every((w) => haystack.includes(w)) &&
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
  }, [groups, q, storage, condition, cheapestAt, sort]);

  const chip = (active: boolean) => (active ? 'filter-chip active' : 'filter-chip');

  return (
    <div className="container page">
      <div className="page-head">
        <div>
          <small className="breadcrumb">Home / Phones</small>
          <h1>All phones</h1>
          <p>Every iPhone on Amazon.eg and Noon, with the store that sells it cheapest.</p>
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
            <legend>Condition</legend>
            {[['all', 'All'], ['new', 'New'], ['refurbished', 'Refurbished']].map(([v, label]) => (
              <button type="button" key={v} className={chip(condition === v)} aria-pressed={condition === v} onClick={() => setCondition(v)}>
                {label}
              </button>
            ))}
          </fieldset>
          <fieldset>
            <legend>Storage</legend>
            {STORAGES.map((v) => (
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
