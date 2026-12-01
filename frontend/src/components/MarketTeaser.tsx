import { Link } from 'react-router-dom';
import { ArrowDownRightIcon, ArrowRightIcon, ChartBarIcon, ScalesIcon } from '@phosphor-icons/react';
import { useInsights } from '../lib/useInsights';
import { conditionLabel, formatPrice, storeLabel } from '../lib/utils';
import { t } from '../lib/i18n';

/** Three headline numbers from the Insights page, on the home page. Hidden until the insights load. */
export function MarketTeaser() {
  const data = useInsights();

  const days = data?.market_daily ?? [];
  const today = [...days].reverse().find((d) => d.compared > 0);
  if (!today) return null;
  const drop = (data?.price_moves ?? []).filter((m) => (m.change ?? 0) < 0)
    .sort((a, b) => (a.change_pct ?? 0) - (b.change_pct ?? 0))[0];
  const winner = today.noon_cheaper === today.amazon_cheaper ? null : today.noon_cheaper > today.amazon_cheaper ? 'noon' : 'amazon';
  const wins = winner === 'noon' ? today.noon_cheaper : today.amazon_cheaper;

  return (
    <section className="market-teaser" aria-label={t('The market today')}>
      <div className="teaser-head">
        <span className="teaser-icon"><ChartBarIcon size={20} /></span>
        <div><strong>{t('The market today')}</strong><small>{t('From today’s prices')}</small></div>
      </div>
      <div className="teaser-fact">
        <ScalesIcon size={16} />
        <p>{winner ? <><b>{storeLabel(winner)}</b> {t('was cheaper on')} <b>{t('{a} of {b}', { a: wins, b: today.compared })}</b> {t('phones sold by both stores')}</> : <>{t('Both stores were cheaper on the same number of phones')}</>}</p>
      </div>
      <div className="teaser-fact">
        <span className="teaser-num">{formatPrice(today.avg_saving)}</span>
        <p>{t('average gap between the two stores for the same phone')}</p>
      </div>
      {drop && (
        <div className="teaser-fact">
          <ArrowDownRightIcon size={16} className="down" />
          <p><b>{drop.model} {drop.storage}{drop.condition !== 'new' ? ` ${conditionLabel(drop.condition)}` : ''}</b> {t('dropped')} <b>{Math.abs(drop.change_pct ?? 0).toFixed(1)}%</b> {t('on {store} this week', { store: storeLabel(drop.platform_key) })}</p>
        </div>
      )}
      <Link className="button secondary small" to="/insights">{t('See all insights')} <ArrowRightIcon size={15} /></Link>
    </section>
  );
}
