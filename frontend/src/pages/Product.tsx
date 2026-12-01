import { usePageTitle } from '../lib/usePageTitle';
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowRightIcon, ArrowUpRightIcon } from '@phosphor-icons/react';
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { PhoneImage } from '../components/PhoneImage';
import { productProvider } from '../lib/api';
import type { PricePoint, ProductGroup } from '../types/product';
import { STORES, conditionLabel, formatDate, formatPrice, stockLabel, storeColor, storeLabel, kTicks } from '../lib/utils';
import { dateLocale, t } from '../lib/i18n';
import { listPath, type Kind } from '../lib/kind';

/** "2026-11-20" -> "20 Nov" (short axis labels that fit on phones). */
const formatDay = (d: string) => {
  const dt = new Date(`${d}T00:00:00`);
  return Number.isNaN(dt.getTime()) ? d : dt.toLocaleDateString(dateLocale(), { day: 'numeric', month: 'short' });
};

export function Product({ groups, loading, kind = 'phones' }: { groups: ProductGroup[]; loading: boolean; kind?: Kind }) {
  const laptops = kind === 'laptops';
  const { id = '' } = useParams();
  const group = groups.find((g) => g.id === id);
  usePageTitle(group ? [group.model, group.storage].filter(Boolean).join(' ') : loading ? null : laptops ? t('Laptop not found') : t('Phone not found'));
  const [history, setHistory] = useState<PricePoint[]>([]);

  useEffect(() => {
    let alive = true;
    setHistory([]);
    if (group) productProvider.getHistory(group.id, 30, kind).then((h) => alive && setHistory(h)).catch(() => alive && setHistory([]));
    return () => {
      alive = false;
    };
  }, [group?.id]);

  if (loading) {
    return (
      <div className="container page" aria-busy="true">
        <div className="product-detail">
          <div className="detail-image sk" style={{ aspectRatio: '1' }} />
          <div className="detail-info">
            <div className="sk sk-line short" /><div className="sk sk-line mid" /><div className="sk" style={{ height: 96 }} /><div className="sk" style={{ height: 96 }} />
          </div>
        </div>
      </div>
    );
  }
  if (!group) {
    return (
      <div className="container page">
        <div className="empty-state">
          <h1>{laptops ? t('Laptop not found') : t('Phone not found')}</h1>
          <p>{laptops ? t('It may not be listed today. Browse all laptops to find a similar one.') : t('It may not be listed today. Browse all phones to find a similar one.')}</p>
          <Link to={listPath(kind)} className="button primary">{laptops ? t('Browse laptops') : t('Browse phones')}</Link>
        </div>
      </div>
    );
  }

  const values = history.flatMap((p) => [p.amazon, p.noon]).filter((v): v is number => v !== null);
  const title = [group.storage, conditionLabel(group.condition)].filter(Boolean).join(' · ');

  return (
    <div className="container page">
      <small className="breadcrumb"><Link to="/">{t('Home')}</Link> / <Link to={listPath(kind)}>{laptops ? t('Laptops') : t('Phones')}</Link> / {group.model}</small>

      <section className="product-detail">
        <div className="detail-image">
          <PhoneImage src={group.imageUrl} alt={`${group.model} ${group.storage ?? ''}`} size="large" laptop={laptops} />
          {group.colors.length > 0 && <p className="color-list">{t('Available in {colors}', { colors: group.colors.join('، ') })}</p>}
        </div>

        <div className="detail-info">
          <small>{group.brand} · {title}</small>
          <h1>{group.model}</h1>
          <p>{t('Prices updated {date}', { date: formatDate(group.updatedAt) })} · {t(group.offers.length === 1 ? '{n} offer' : '{n} offers', { n: group.offers.length })}</p>

          <div className="detail-offers">
            {STORES.map((store) => {
              const offer = group.byStore[store];
              const best = group.onBothStores && group.cheapest?.store === store;
              if (!offer) {
                return (
                  <div className="offer-card missing" key={store}>
                    <div>
                      <span><i className="store-dot" style={{ background: storeColor(store) }} />{storeLabel(store)}</span>
                      <small>{t('Not sold at {store} today', { store: storeLabel(store) })}</small>
                    </div>
                  </div>
                );
              }
              return (
                <div className={best ? 'offer-card best' : 'offer-card'} key={store}>
                  <div>
                    <span><i className="store-dot" style={{ background: storeColor(store) }} />{storeLabel(store)}</span>
                    {best && <span className="cheapest">{t('Cheapest today')}</span>}
                    <strong>{formatPrice(offer.price, offer.currency)}</strong>
                    <small>
                      {stockLabel(offer.stock)}
                      {offer.rating ? ` · ${t('rating')} ${offer.rating}` : ''}
                      {offer.color ? ` · ${offer.color}` : ''}
                    </small>
                  </div>
                  <a href={offer.url} target="_blank" rel="noopener noreferrer" className={best ? 'button primary' : 'button secondary'}>
                    {t(best ? 'Buy at {store}' : 'View at {store}', { store: storeLabel(store) })} <ArrowUpRightIcon size={15} />
                  </a>
                </div>
              );
            })}
          </div>

          {group.onBothStores && group.cheapest && (
            <div className="saving-banner">
              <span>{t('Buying at {store} saves you', { store: storeLabel(group.cheapest.store) })} <strong>{formatPrice(group.savings)}</strong></span>
            </div>
          )}
        </div>
      </section>

      <section className="history-card" aria-labelledby="history-title">
        <div className="section-heading">
          <div>
            <h2 id="history-title">{t('Price history')}</h2>
            <p className="muted">{t('Lowest price at each store, day by day')}</p>
          </div>
        </div>
        {history.length > 1 ? (
          <>
            <div className="chart">
              <ResponsiveContainer width="100%" height={280}>
                <LineChart data={history} margin={{ top: 10, right: 18, left: 4, bottom: 4 }}>
                  <CartesianGrid vertical={false} stroke="var(--viz-grid)" />
                  <XAxis dataKey="date" tick={{ fontSize: 12, fill: 'var(--viz-axis)' }} axisLine={false} tickLine={false} tickMargin={8} tickFormatter={(d: string) => formatDay(d)} minTickGap={18} />
                  <YAxis domain={['auto', 'auto']} tickFormatter={kTicks(history.flatMap((h) => [h.amazon, h.noon]))} width={52} allowDecimals tick={{ fontSize: 12, fill: 'var(--viz-axis)' }} axisLine={false} tickLine={false} />
                  <Tooltip formatter={(v) => formatPrice(Number(v))}
                    contentStyle={{ background: 'var(--tooltip-bg)', border: '1px solid var(--line)', borderRadius: 12, fontSize: 12, color: 'var(--ink)' }}
                    labelStyle={{ color: 'var(--ink)', fontWeight: 600 }} itemStyle={{ color: 'var(--ink)' }} />
                  <Legend verticalAlign="top" align="right" height={32} iconType="plainline" wrapperStyle={{ fontSize: 12 }} />
                  <Line type="monotone" dataKey="amazon" name={storeLabel('amazon')} stroke="var(--viz-amazon)" strokeWidth={2} connectNulls dot={false} />
                  <Line type="monotone" dataKey="noon" name={storeLabel('noon')} stroke="var(--viz-noon)" strokeWidth={2} strokeDasharray="6 4" connectNulls dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
            <div className="history-stats">
              <div><small>{t('Lowest seen')}</small><strong>{formatPrice(Math.min(...values))}</strong></div>
              <div><small>{t('Highest seen')}</small><strong>{formatPrice(Math.max(...values))}</strong></div>
              <div><small>{t('Gap today')}</small><strong>{formatPrice(group.savings)}</strong></div>
            </div>
          </>
        ) : (
          <p className="muted history-empty">{laptops ? t('Price history for this laptop will appear here after a few days of updates.') : t('Price history for this phone will appear here after a few days of updates.')}</p>
        )}
      </section>

      <section className="details-grid">
        <div className="surface">
          <h2>{laptops ? t('Laptop details') : t('Phone details')}</h2>
          {[
            ['Brand', group.brand],
            ['Model', group.model],
            ['Storage', group.storage ?? t('Not listed')],
            ['Condition', conditionLabel(group.condition)],
            ['Colors found', group.colors.join(', ') || t('Not listed')],
            ['Last updated', formatDate(group.updatedAt)],
          ].map(([k, v]) => (
            <div className="detail-line" key={k}><span>{t(k)}</span><strong>{v}</strong></div>
          ))}
        </div>
        <div className="surface">
          <h2>{t('How we compare')}</h2>
          <p>{t('We only compare offers for the same model, storage and condition, so the saving you see is real. Prices are set by each store and may change when you open the offer.')}</p>
          <Link to="/#faq">{t('Read the common questions')} <ArrowRightIcon size={16} /></Link>
        </div>
      </section>
    </div>
  );
}
