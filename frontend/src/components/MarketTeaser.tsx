import { Link } from 'react-router-dom';
import { ArrowDownRightIcon, ArrowRightIcon, ChartBarIcon, ScalesIcon } from '@phosphor-icons/react';
import { useInsights } from '../lib/useInsights';
import { conditionLabel, formatPrice, storeLabel } from '../lib/utils';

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
    <section className="market-teaser" aria-label="The market today">
      <div className="teaser-head">
        <span className="teaser-icon"><ChartBarIcon size={20} /></span>
        <div><strong>The market today</strong><small>From today&rsquo;s prices</small></div>
      </div>
      <div className="teaser-fact">
        <ScalesIcon size={16} />
        <p>{winner ? <><b>{storeLabel(winner)}</b> was cheaper on <b>{wins} of {today.compared}</b> phones sold by both stores</> : <>Both stores were cheaper on the same number of phones</>}</p>
      </div>
      <div className="teaser-fact">
        <span className="teaser-num">{formatPrice(today.avg_saving)}</span>
        <p>average gap between the two stores for the same phone</p>
      </div>
      {drop && (
        <div className="teaser-fact">
          <ArrowDownRightIcon size={16} className="down" />
          <p><b>{drop.model} {drop.storage}{drop.condition !== 'new' ? ` ${conditionLabel(drop.condition)}` : ''}</b> dropped <b>{Math.abs(drop.change_pct ?? 0).toFixed(1)}%</b> on {storeLabel(drop.platform_key)} this week</p>
        </div>
      )}
      <Link className="button secondary small" to="/insights">See all insights <ArrowRightIcon size={15} /></Link>
    </section>
  );
}
