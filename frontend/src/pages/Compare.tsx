import { usePageTitle } from '../lib/usePageTitle';
import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowRightIcon } from '@phosphor-icons/react';
import { PhoneImage } from '../components/PhoneImage';
import type { ProductGroup, Store } from '../types/product';
import { STORES, conditionLabel, formatPrice, storeColor, storeLabel } from '../lib/utils';
import { t } from '../lib/i18n';
import { itemPath, type Kind } from '../lib/kind';
import { useLaptops } from '../lib/useLaptops';

export function Compare({ groups: phoneGroups, loading: phonesLoading }: { groups: ProductGroup[]; loading: boolean }) {
  usePageTitle(t('Compare prices'));
  // phones or laptops (?category=laptops); laptops load the first time they are picked
  const [params, setParams] = useSearchParams();
  const kind: Kind = params.get('category') === 'laptops' ? 'laptops' : 'phones';
  const laptops = useLaptops(kind === 'laptops');
  const groups = kind === 'laptops' ? laptops.groups : phoneGroups;
  const loading = kind === 'laptops' ? laptops.loading : phonesLoading;
  const setKind = (k: Kind) => {
    const next = new URLSearchParams(params);
    if (k === 'phones') next.delete('category'); else next.set('category', k);
    setParams(next, { replace: true });
  };
  const nameOf = (g: ProductGroup) =>
    kind === 'laptops' && !g.model.toLowerCase().startsWith(g.brand.toLowerCase()) ? `${g.brand} ${g.model}` : g.model;
  const [filter, setFilter] = useState<'all' | Store>('all');
  const [sort, setSort] = useState<'saving' | 'price'>('saving');

  const matched = groups.filter((g) => g.onBothStores);
  // A phone with the same price on both stores is cheaper at neither (counted the same way as /insights).
  const winner = (g: ProductGroup): Store | 'same' => (g.savings > 0 && g.cheapest ? g.cheapest.store : 'same');
  const rows = matched
    .filter((g) => filter === 'all' || winner(g) === filter)
    .sort((a, b) => (sort === 'price' ? (a.cheapest?.price ?? 0) - (b.cheapest?.price ?? 0) : b.savings - a.savings));
  const wins = (s: Store | 'same') => matched.filter((g) => winner(g) === s).length;
  const biggest = Math.max(0, ...matched.map((g) => g.savings));

  return (
    <div className="container page">
      <div className="page-head">
        <div>
          <nav aria-label={t('Breadcrumb')}><small className="breadcrumb"><Link to="/">{t('Home')}</Link> / <span aria-current="page">{t('Compare')}</span></small></nav>
          <h1>{t('Compare smarter')}<span>.</span></h1>
          <p>{t(kind === 'laptops' ? 'Laptops on both stores, side by side.' : 'Phones on both stores, side by side.')}</p>
        </div>
        <div className="tab-switch kind-switch" role="group" aria-label={t('Products')}>
          {(['phones', 'laptops'] as const).map((k) => (
            <button key={k} type="button" aria-pressed={kind === k} className={kind === k ? 'active' : ''} onClick={() => setKind(k)}>
              {t(k === 'phones' ? 'Phones' : 'Laptops')}
            </button>
          ))}
        </div>
      </div>

      <div className="compare-stats">
        <div><strong>{matched.length}</strong><small>{t('on both stores')}{wins('same') > 0 && <> ({t('{n} same price', { n: wins('same') })})</>}</small></div>
        <div><strong>{wins('amazon')}<i className="store-dot amazon" /></strong><small>{t('cheaper at Amazon.eg')}</small></div>
        <div><strong>{wins('noon')}<i className="store-dot noon" /></strong><small>{t('cheaper at Noon')}</small></div>
        <div><strong>{formatPrice(biggest)}</strong><small>{t('biggest gap today')}</small></div>
      </div>

      <div className="compare-toolbar">
        <div className="filter-tabs" role="group" aria-label={t('Cheaper at')}>
          <span className="filter-tabs-label">{t('Cheaper at')}</span>
          {([['all', 'All'], ['amazon', 'Amazon.eg'], ['noon', 'Noon']] as const).map(([v, label]) => (
            <button type="button" className={filter === v ? 'active' : ''} aria-pressed={filter === v} onClick={() => setFilter(v)} key={v}>
              {v === 'all' ? t(label) : storeLabel(v)}
            </button>
          ))}
        </div>
        <label>
          {t('Sort')}
          <select value={sort} onChange={(e) => setSort(e.target.value as 'saving' | 'price')}>
            <option value="saving">{t('Biggest saving')}</option>
            <option value="price">{t('Lowest price')}</option>
          </select>
        </label>
      </div>

      <div className="compare-list" aria-busy={loading}>
        {rows.map((g) => {
          const max = Math.max(...STORES.map((s) => g.byStore[s]?.price ?? 0));
          return (
            <div className="compare-row" key={g.id}>
              <div className="compare-product">
                <div className="mini-photo small"><PhoneImage src={g.imageUrl} alt="" laptop={kind === 'laptops'} /></div>
                <div>
                  <Link to={itemPath(kind, g.id)} className="card-link compare-name">{nameOf(g)}</Link>
                  <small>{[g.storage, conditionLabel(g.condition)].filter(Boolean).join(' · ')}</small>
                </div>
              </div>
              <div className="store-prices">
                {STORES.map((s) => {
                  const price = g.byStore[s]?.price ?? null;
                  const best = g.cheapest?.store === s;
                  return (
                    <div className="store-price" key={s}>
                      <span><i className="store-dot" style={{ background: storeColor(s) }} />{storeLabel(s)}</span>
                      <span className="bar-track" aria-hidden="true">
                        <span className={best ? 'bar best' : 'bar'} style={{ width: `${price && max ? Math.round((price / max) * 100) : 0}%` }} />
                      </span>
                      <strong className={best ? 'best-price' : ''}>{formatPrice(price)}</strong>
                    </div>
                  );
                })}
              </div>
              {g.savings > 0 ? (
                <div className="saving-pill">
                  {t('Save {price}', { price: formatPrice(g.savings) })}
                  <small>{t('at {store}', { store: g.cheapest ? storeLabel(g.cheapest.store) : '—' })}</small>
                </div>
              ) : (
                <div className="saving-pill even">{t('Same price')}<small>{t('on both stores')}</small></div>
              )}
              <span className="round-link" aria-hidden="true"><ArrowRightIcon size={16} /></span>
            </div>
          );
        })}
      </div>

      {!loading && !rows.length && (
        <div className="empty-state">
          <h3>{t(kind === 'laptops' ? 'No laptops to compare here today' : 'No phones to compare here today')}</h3>
          <p>{t('None of today’s products match this filter. Try “All”.')}</p>
        </div>
      )}
      {!loading && rows.length > 0 && <p className="muted note">{t('Shorter bar means a lower price. The cheaper store’s bar is green.')}</p>}
    </div>
  );
}
