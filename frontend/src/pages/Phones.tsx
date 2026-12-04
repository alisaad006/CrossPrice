import { usePageTitle } from '../lib/usePageTitle';
import { useEffect, useMemo, useRef, useState } from 'react';
import { FunnelSimpleIcon, XIcon } from '@phosphor-icons/react';
import { Link, useSearchParams } from 'react-router-dom';
import { Pagination } from '../components/Pagination';
import { ProductCard, ProductCardSkeleton } from '../components/ProductCard';
import { SearchBar } from '../components/SearchBar';
import type { ProductGroup, Store } from '../types/product';
import { t } from '../lib/i18n';
import type { Kind } from '../lib/kind';
import { storeLabel } from '../lib/utils';
import { matchesSearch, searchWords } from '../lib/search';

type Sort = 'lowest' | 'highest' | 'saving' | 'name';
/** Budget ranges (EGP, lowest price of the phone). */
const PHONE_BUDGETS: [string, string, number, number][] = [
  ['all', 'Any', 0, Infinity], ['u10', 'Under 10K', 0, 10000], ['10-20', '10K to 20K', 10000, 20000],
  ['20-35', '20K to 35K', 20000, 35000], ['35-60', '35K to 60K', 35000, 60000], ['60+', '60K +', 60000, Infinity],
];
const gbOf = (s: string | null) => (s ? parseFloat(s) * (s.endsWith('TB') ? 1024 : 1) : 0);

const CONDITIONS: [string, string][] = [['all', 'All'], ['new', 'New'], ['refurbished', 'Refurbished'], ['used', 'Used']];
const STORES_AT = [['all', 'Any store'], ['amazon', 'Amazon.eg'], ['noon', 'Noon']] as const;
const SORTS: Sort[] = ['lowest', 'highest', 'saving', 'name'];
/** Phones per page: only these cards (and their photos) are drawn, so the page stays light. */
export const PER_PAGE = 12;

/** Laptop prices are higher: their own budget ranges. */
const LAPTOP_BUDGETS: [string, string, number, number][] = [
  ['all', 'Any', 0, Infinity], ['u20', 'Under 20K', 0, 20000], ['20-35', '20K to 35K', 20000, 35000],
  ['35-50', '35K to 50K', 35000, 50000], ['50-80', '50K to 80K', 50000, 80000], ['80+', '80K +', 80000, Infinity],
];

export function Phones({ groups, loading, kind = 'phones' }: { groups: ProductGroup[]; loading: boolean; kind?: Kind }) {
  const laptops = kind === 'laptops';
  const BUDGETS = laptops ? LAPTOP_BUDGETS : PHONE_BUDGETS;
  usePageTitle(laptops ? t('All laptops') : t('All phones'));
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
    const words = searchWords(q);          // Arabic words, Arabic digits and "iphone16" too
    const price = (g: ProductGroup) => g.cheapest?.price ?? Infinity;
    const [, , lo, hi] = BUDGETS.find((b) => b[0] === budget) ?? BUDGETS[0];
    return groups
      .filter((g) => {
        const haystack = `${g.brand} ${g.model} ${g.storage ?? ''} ${g.colors.join(' ')}`;
        const p = g.cheapest?.price;
        return (
          matchesSearch(haystack, words) &&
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
    ? t(laptops ? (filtered.length === 1 ? '{n} laptop' : '{n} laptops') : filtered.length === 1 ? '{n} phone' : '{n} phones', { n: filtered.length })
    : t(laptops ? '{a}–{b} of {n} laptops' : '{a}–{b} of {n} phones', { a: from, b: from + shown.length - 1, n: filtered.length });

  const chip = (active: boolean) => (active ? 'filter-chip active' : 'filter-chip');

  return (
    <div className="container page">
      <div className="page-head">
        <div>
          <nav aria-label={t('Breadcrumb')}><small className="breadcrumb"><Link to="/">{t('Home')}</Link> / <span aria-current="page">{laptops ? t('Laptops') : t('Phones')}</span></small></nav>
          <h1>{laptops ? t('All laptops') : t('All phones')}</h1>
          <p>{t(brands.length === 1 ? '{n} brand, both stores, cheapest first.' : '{n} brands, both stores, cheapest first.', { n: brands.length || 9 })}</p>
          {laptops && <p className="muted">{t('Same model means the same processor, graphics card and memory; storage is compared separately.')}</p>}
        </div>
        <SearchBar initial={q} kind={kind} />
      </div>

      <div className="catalog-layout">
        {sheet && <button type="button" className="sheet-backdrop" aria-label={t('Close filters')} onClick={() => setSheet(false)} />}
        <aside id="phone-filters" className={sheet ? 'filters open' : 'filters'} aria-label={t('Filters')}>
          <div className="filter-head">
            <h2>{t('Filters')}</h2>
            <span className="filter-head-actions">
              {active > 0 && <button type="button" onClick={reset}>{t('Reset')}</button>}
              <button type="button" className="sheet-close" aria-label={t('Close filters')} onClick={() => setSheet(false)}><XIcon size={20} /></button>
            </span>
          </div>
          <fieldset>
            <legend>{t('Brand')}</legend>
            <button type="button" className={chip(brand === 'all')} aria-pressed={brand === 'all'} onClick={() => setBrand('all')}>{t('All')}</button>
            {brands.map(([b, n]) => (
              <button type="button" key={b} className={chip(brand === b)} aria-pressed={brand === b} onClick={() => setBrand(b)}>
                {b} <small className="chip-count">{n}</small>
              </button>
            ))}
          </fieldset>
          <fieldset>
            <legend>{t('Budget')}</legend>
            {budgets.map(([v, label, lo, hi]) => (
              <button type="button" key={v} className={chip(budget === v)} aria-pressed={budget === v} onClick={() => setBudget(v)}>
                {t(label)}{v !== 'all' && !loading && <small className="chip-count">{budgetCount(lo, hi)}</small>}
              </button>
            ))}
          </fieldset>
          <fieldset>
            <legend>{t('Condition')}</legend>
            {conditions.map(([v, label]) => (
              <button type="button" key={v} className={chip(condition === v)} aria-pressed={condition === v} onClick={() => setCondition(v)}>
                {t(label)}{v !== 'all' && !loading && <small className="chip-count">{conditionCount(v)}</small>}
              </button>
            ))}
          </fieldset>
          <fieldset>
            <legend>{t('Storage')}</legend>
            {storages.map((v) => (
              <button type="button" key={v} className={chip(storage === v)} aria-pressed={storage === v} onClick={() => setStorage(v)}>
                {v === 'all' ? t('Any') : v}
              </button>
            ))}
          </fieldset>
          <fieldset>
            <legend>{t('Cheapest at')}</legend>
            {STORES_AT.map(([v, label]) => (
              <button type="button" key={v} className={chip(cheapestAt === v)} aria-pressed={cheapestAt === v} onClick={() => setCheapestAt(v)}>
                {v === 'all' ? t(label) : storeLabel(v)}
              </button>
            ))}
          </fieldset>
          <button type="button" className="button primary sheet-done" onClick={() => setSheet(false)}>
            {t(laptops ? (filtered.length === 1 ? 'Show {n} laptop' : 'Show {n} laptops') : filtered.length === 1 ? 'Show {n} phone' : 'Show {n} phones', { n: filtered.length })}
          </button>
        </aside>

        <section className="catalog" aria-label={t('Results')} ref={top}>
          <div className="catalog-toolbar">
            <span aria-live="polite">{loading ? (laptops ? t('Loading laptops…') : t('Loading phones…')) : count}</span>
            <button type="button" className="button secondary small filters-toggle" aria-expanded={sheet} aria-controls="phone-filters" onClick={() => setSheet(true)}>
              <FunnelSimpleIcon size={16} /> {t('Filters')}{active > 0 && <b className="filters-count">{active}</b>}
            </button>
            <label>
              {t('Sort')}
              <select value={sort} onChange={(e) => setSort(e.target.value as Sort)}>
                <option value="lowest">{t('Lowest price')}</option>
                <option value="highest">{t('Highest price')}</option>
                <option value="saving">{t('Biggest saving')}</option>
                <option value="name">{t('Name')}</option>
              </select>
            </label>
          </div>
          {loading ? (
            <div className="product-grid" aria-busy="true">
              {Array.from({ length: PER_PAGE }, (_, i) => <ProductCardSkeleton key={i} />)}
            </div>
          ) : filtered.length ? (
            <>
              <div className="product-grid">{shown.map((g) => <ProductCard key={g.id} group={g} kind={kind} />)}</div>
              <Pagination page={page} total={pages} onPage={goTo} />
            </>
          ) : (
            <div className="empty-state">
              <h3>{q ? t(laptops ? 'No laptops match “{q}”' : 'No phones match “{q}”', { q }) : t(laptops ? 'No laptops match your filters' : 'No phones match your filters')}</h3>
              <p>{t('Try a shorter search, another storage size, or reset the filters.')}</p>
              <button className="button primary" type="button" onClick={reset}>{q ? t('Clear search and filters') : t('Reset filters')}</button>
              {q && (
                <p className="muted">
                  <Link to={`${laptops ? '/phones' : '/laptops'}?q=${encodeURIComponent(q)}`}>
                    {t(laptops ? 'Search phones for “{q}”' : 'Search laptops for “{q}”', { q })}
                  </Link>
                </p>
              )}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
