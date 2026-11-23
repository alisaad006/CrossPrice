import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowDownRight, ArrowRight, BarChart3, Scale } from 'lucide-react';
import { productProvider } from '../lib/api';
import { conditionLabel, formatPrice, storeLabel } from '../lib/utils';
import type { Insights } from '../types/insights';

/** Three headline numbers from the Insights page, on the home page. Hidden until the insights load. */
export function MarketTeaser() {
  const [data, setData] = useState<Insights | null>(null);
  useEffect(() => {
    let alive = true;
    productProvider.getInsights().then((d) => { if (alive) setData(d); }).catch(() => { /* the home page works without it */ });
    return () => { alive = false; };
  }, []);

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
        <span className="teaser-icon"><BarChart3 size={20} /></span>
        <div><strong>The market today</strong><small>From the CrossPrice data warehouse</small></div>
      </div>
      <div className="teaser-fact">
        <Scale size={16} />
        <p>{winner ? <><b>{storeLabel(winner)}</b> was cheaper on <b>{wins} of {today.compared}</b> phones sold by both stores</> : <>Both stores were cheaper on the same number of phones</>}</p>
      </div>
      <div className="teaser-fact">
        <span className="teaser-num">{formatPrice(today.avg_saving)}</span>
        <p>average gap between the two stores for the same phone</p>
      </div>
      {drop && (
        <div className="teaser-fact">
          <ArrowDownRight size={16} className="down" />
          <p><b>{drop.model} {drop.storage}{drop.condition !== 'new' ? ` ${conditionLabel(drop.condition)}` : ''}</b> dropped <b>{Math.abs(drop.change_pct ?? 0).toFixed(1)}%</b> on {storeLabel(drop.platform_key)} this week</p>
        </div>
      )}
      <Link className="button primary" to="/insights">See all insights <ArrowRight size={15} /></Link>
    </section>
  );
}
