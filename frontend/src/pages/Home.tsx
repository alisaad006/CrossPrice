import { usePageTitle } from '../lib/usePageTitle';
import { Link } from 'react-router-dom';
import {
  ArrowRightIcon, ArrowsLeftRightIcon, CheckCircleIcon, MagnifyingGlassIcon, ShoppingBagIcon, LightningIcon,
} from '@phosphor-icons/react';
import { SearchBar } from '../components/SearchBar';
import { ProductCard, ProductCardSkeleton } from '../components/ProductCard';
import { PhoneImage } from '../components/PhoneImage';
import { Reveal } from '../components/Reveal';
import { TaglineReveal } from '../components/TaglineReveal';
import { useInsights } from '../lib/useInsights';
import type { ProductGroup } from '../types/product';
import type { MarketDay } from '../types/insights';
import { STORES, conditionLabel, formatPrice, storeLabel } from '../lib/utils';
import { dateLocale, t } from '../lib/i18n';

const CTA = 'Find the lowest price';
const num = (n: number) => new Intl.NumberFormat('en-US').format(n);
const shortDay = (dt: string) => new Date(`${dt}T00:00:00`).toLocaleDateString(dateLocale(), { day: 'numeric', month: 'short' });

export const FAQ: [string, string][] = [
  ['Does CrossPrice sell phones?', 'No. CrossPrice only compares prices. When you pick an offer you go straight to Amazon.eg or Noon and buy there, under the store’s own delivery and warranty.'],
  ['How fresh are the prices?', 'Noon is read every morning at 7:00 and Amazon.eg at 7:30 Cairo time. Every phone page shows the day its prices were read.'],
  ['How do you know it is the same phone?', 'Two offers are compared only when the model, the storage and the condition all match. A 128GB phone is never compared with a 256GB one, and a refurbished phone is never compared with a new one.'],
  ['Which brands do you cover?', 'Apple, Samsung, Xiaomi (with Redmi and Poco), Oppo, Huawei, Honor, Realme, Vivo and Infinix.'],
  ['Which stores do you compare?', 'Amazon.eg and Noon Egypt. Prices are in Egyptian pounds.'],
  ['Why is a phone shown in one store only?', 'Some phones are only listed by one store on a given day. They still show their price, and the comparison appears when the other store lists them.'],
  ['Is the price final?', 'It is the listed price when we read it. Stores can change prices or stock during the day, so the price on the store page when you buy is the one that counts.'],
  ['Do I need an account?', 'No. CrossPrice is free and has no sign up. The only things saved are your light or dark theme and your language, in your own browser.'],
  ['Can I ask in Arabic?', 'Yes. The assistant at the bottom right understands Arabic, English and Franco, for example “ارخص سامسونج a56”, and answers from the same daily prices.'],
];

/** Hero card: the biggest saving today, with the two prices drawn as bars so the gap is seen before it is read. */
function LiveCard({ g }: { g: ProductGroup | null }) {
  if (!g) return <div className="glass-card live-card sk" aria-hidden="true" />;
  const max = Math.max(...STORES.map((s) => g.byStore[s]?.price ?? 0));
  return (
    <Reveal as="aside" className="glass-card live-card" aria-label={t('Biggest saving today')}>
      <div className="live-top">
        <span className="pill"><LightningIcon size={14} weight="fill" /> {t('Biggest saving today')}</span>
      </div>
      <div className="live-phone">
        <div className="mini-photo"><PhoneImage src={g.imageUrl} alt="" /></div>
        <div>
          <strong>{g.model}</strong>
          <small>{[g.storage, conditionLabel(g.condition)].filter(Boolean).join(' · ')}</small>
        </div>
      </div>
      <div className="duel" role="list">
        {STORES.map((s) => {
          const price = g.byStore[s]?.price ?? null;
          const best = g.cheapest?.store === s;
          return (
            <div className={best ? 'duel-row best' : 'duel-row'} role="listitem" key={s}>
              <span className="duel-store"><i className={`store-dot ${s}`} />{storeLabel(s)}</span>
              <span className="duel-track" aria-hidden="true"><span style={{ width: `${price && max ? (price / max) * 100 : 0}%` }} /></span>
              <strong>{formatPrice(price)}</strong>
            </div>
          );
        })}
      </div>
      <div className="live-saving">
        <div><small>{t('You keep')}</small><strong className="hi">{formatPrice(g.savings)}</strong></div>
        <Link className="button primary small" to={`/product/${encodeURIComponent(g.id)}`}>{t('Open')} <ArrowRightIcon size={16} /></Link>
      </div>
    </Reveal>
  );
}

/** Ring: share of today's matched phones that are cheaper at each store. */
function WinRing({ day }: { day: MarketDay }) {
  const total = day.compared || 1;
  const r = 44, c = 2 * Math.PI * r;
  const parts: [string, number][] = [['var(--store-noon)', day.noon_cheaper], ['var(--store-amazon)', day.amazon_cheaper], ['var(--viz-same)', day.same_price]];
  let offset = 0;
  const leader = day.noon_cheaper >= day.amazon_cheaper ? 'noon' : 'amazon';
  const pct = Math.round(((leader === 'noon' ? day.noon_cheaper : day.amazon_cheaper) / total) * 100);
  return (
    <div className="ring-wrap">
      <svg viewBox="0 0 120 120" className="ring" role="img" aria-label={t('{store} cheaper on {pct}% of phones sold by both', { store: storeLabel(leader), pct })}>
        <circle cx="60" cy="60" r={r} className="ring-track" />
        {parts.map(([color, n]) => {
          const len = (n / total) * c;
          const el = n > 0 && (
            <circle key={color} cx="60" cy="60" r={r} fill="none" stroke={color} strokeWidth="10" strokeLinecap="round"
              strokeDasharray={`${Math.max(len - 4, 0.1)} ${c}`} strokeDashoffset={-offset} transform="rotate(-90 60 60)" />
          );
          offset += len;
          return el;
        })}
        <text x="60" y="58" textAnchor="middle" className="ring-num">{pct}%</text>
        <text x="60" y="76" textAnchor="middle" className="ring-label">{storeLabel(leader)}</text>
      </svg>
      <ul className="ring-legend">
        <li><i className="store-dot noon" />{storeLabel('noon')} <b>{day.noon_cheaper}</b></li>
        <li><i className="store-dot amazon" />{storeLabel('amazon')} <b>{day.amazon_cheaper}</b></li>
        {day.same_price > 0 && <li><i className="store-dot same" />{t('Same')} <b>{day.same_price}</b></li>}
      </ul>
    </div>
  );
}

/** Bars: average gap per day; today is the lit bar with its value above it (as in the reference design). */
function GapBars({ days }: { days: MarketDay[] }) {
  const pts = days.filter((d) => d.avg_saving != null).slice(-7);
  if (pts.length < 2) return null;
  const max = Math.max(...pts.map((d) => d.avg_saving!));
  return (
    <div className="gap-bars" role="img" aria-label={t('Average gap per day, today {price}', { price: formatPrice(pts[pts.length - 1].avg_saving) })}>
      {pts.map((d, i) => {
        const today = i === pts.length - 1;
        return (
          <div className={today ? 'gb today' : 'gb'} key={d.dt} title={`${shortDay(d.dt)}: ${formatPrice(d.avg_saving)}`}>
            {today && <span className="gb-tip">{formatPrice(d.avg_saving)}</span>}
            <span className="gb-bar" style={{ height: `${Math.max((d.avg_saving! / max) * 100, 6)}%` }} />
            <small>{shortDay(d.dt).split(' ')[0]}</small>
          </div>
        );
      })}
    </div>
  );
}

export function Home({ groups, loading }: { groups: ProductGroup[]; loading: boolean }) {
  usePageTitle();
  const insights = useInsights();
  const matched = groups.filter((g) => g.onBothStores).sort((a, b) => b.savings - a.savings);
  const featured = matched[0] ?? null;
  const deals = [...matched, ...groups.filter((g) => !g.onBothStores)].slice(0, 4);
  const brands = Object.values(
    groups.reduce<Record<string, { brand: string; phones: number }>>((acc, g) => {
      (acc[g.brand] ??= { brand: g.brand, phones: 0 }).phones += 1;
      return acc;
    }, {}),
  ).sort((a, b) => b.phones - a.phones);
  const days = insights?.market_daily ?? [];
  const today = days[days.length - 1];
  const lastWithBoth = [...days].reverse().find((d) => d.compared > 0);
  const listings = today ? today.amazon_listings + today.noon_listings : null;
  const refurbished = groups.filter((g) => g.condition !== 'new').length;
  const cheapest = groups.filter((g) => g.cheapest?.price != null).sort((a, b) => (a.cheapest?.price ?? 0) - (b.cheapest?.price ?? 0))[0];

  return (
    <>
      <section className="container hero glass-hero" aria-labelledby="hero-title">
        <div className="hero-content">
          <span className="pill"><i className="live-dot" aria-hidden="true" />{t('Updated this morning')}</span>
          <h1 id="hero-title" className="hero-title">{t('Same phone.')}<br />{t('Lower price.')}</h1>
          <p className="hero-sub">{t('Amazon.eg and Noon, side by side, every morning.')}</p>
          <SearchBar cta={t(CTA)} />
          <div className="stat-row">
            <div className="glass-card stat"><strong>{listings != null ? num(listings) : '—'}</strong><small>{t('listings today')}</small></div>
            <div className="glass-card stat"><strong>{brands.length || '—'}</strong><small>{t(brands.length === 1 ? 'brand' : 'brands')}</small></div>
            <div className="glass-card stat"><strong className="hi">{lastWithBoth?.avg_saving != null ? formatPrice(lastWithBoth.avg_saving) : '—'}</strong><small>{t('average gap')}</small></div>
          </div>
        </div>
        <LiveCard g={loading ? null : featured} />
      </section>

      <div className="container">
        <Reveal as="section" className="section" aria-labelledby="how-title">
          <h2 id="how-title" className="section-title">{t('How it works')}</h2>
          <ol className="steps glass-steps">
            {([
              ['Search', 'Type the phone', MagnifyingGlassIcon],
              ['Compare', 'Both stores, side by side', ArrowsLeftRightIcon],
              ['Buy', 'At the lower price', ShoppingBagIcon],
            ] as const).map(([title, b, Icon], i) => (
              <li className="glass-card step-card" key={title}>
                <span className="step-icon"><Icon size={22} /></span>
                <span className="step-num">0{i + 1}</span>
                <h3>{t(title)}</h3>
                <p>{t(b)}</p>
              </li>
            ))}
          </ol>
        </Reveal>

        <Reveal as="section" className="section" aria-labelledby="today-title">
          <div className="section-heading">
            <h2 id="today-title" className="section-title">{t('Today in numbers')}</h2>
            <Link to="/insights">{t('All insights')} <ArrowRightIcon size={16} /></Link>
          </div>
          <div className="bento">
            <article className="glass-card tile tile-ring">
              <h3>{t('Who is cheaper')}</h3>
              {lastWithBoth ? <WinRing day={lastWithBoth} /> : <div className="sk" style={{ height: 140 }} />}
              <small className="tile-foot">{lastWithBoth ? t('{n} phones on both stores', { n: lastWithBoth.compared }) : ''}</small>
            </article>
            <article className="glass-card tile tile-bars">
              <h3>{t('Average gap')}</h3>
              {days.length ? <GapBars days={days} /> : <div className="sk" style={{ height: 140 }} />}
              <small className="tile-foot">{t('same phone, per day')}</small>
            </article>
            <Link className="glass-card tile tile-num tile-link" to={cheapest ? `/product/${encodeURIComponent(cheapest.id)}` : '/phones'}>
              <h3>{t('Cheapest phone')}</h3>
              <strong className="big hi">{cheapest?.cheapest ? formatPrice(cheapest.cheapest.price) : '—'}</strong>
              <small className="tile-foot">{cheapest ? `${cheapest.model} ${cheapest.storage ?? ''}` : ''}</small>
            </Link>
            <article className="glass-card tile tile-num">
              <h3>{t('Phones tracked')}</h3>
              <strong className="big">{groups.length ? num(groups.length) : '—'}</strong>
              <small className="tile-foot">{refurbished ? t('{n} refurbished or used', { n: num(refurbished) }) : ''}</small>
            </article>
            <article className="glass-card tile tile-brands">
              <h3>{t('Brands')}</h3>
              <div className="chip-cloud">
                {brands.map((b) => (
                  <Link key={b.brand} className="chip" to={`/phones?brand=${encodeURIComponent(b.brand)}`}>
                    {b.brand} <b>{b.phones}</b>
                  </Link>
                ))}
              </div>
            </article>
          </div>
        </Reveal>
      </div>

      <TaglineReveal lines={[t('Same phone. Same storage.'), t('Only the price changes.')]} />

      <div className="container">
        <Reveal as="section" className="section" aria-labelledby="deals-title">
          <div className="section-heading">
            <h2 id="deals-title" className="section-title">{t('Biggest savings')}</h2>
            <Link to="/compare">{t('Compare all')} <ArrowRightIcon size={16} /></Link>
          </div>
          <div className="product-grid deals-grid" aria-busy={loading}>
            {loading
              ? Array.from({ length: 4 }, (_, i) => <ProductCardSkeleton key={i} />)
              : deals.map((g) => <ProductCard key={g.id} group={g} />)}
          </div>
        </Reveal>

        <Reveal as="section" className="section faq-layout" id="faq" aria-labelledby="faq-title">
          <h2 id="faq-title" className="section-title">{t('Questions')}</h2>
          <div className="faq-list glass-card">
            {FAQ.map(([q, a]) => (
              <details key={q}>
                <summary>{t(q)}</summary>
                <p>{t(a)}</p>
              </details>
            ))}
          </div>
        </Reveal>

        <Reveal as="section" className="glass-card final-cta" aria-labelledby="cta-title">
          <h2 id="cta-title">{t('Check before you buy')}</h2>
          <SearchBar cta={t(CTA)} />
          <div className="assurances">
            <span><CheckCircleIcon size={16} weight="fill" />{t('Free')}</span>
            <span><CheckCircleIcon size={16} weight="fill" />{t('No account')}</span>
            <span><CheckCircleIcon size={16} weight="fill" />{t('Straight to the store')}</span>
          </div>
        </Reveal>
      </div>

      <script type="application/ld+json" dangerouslySetInnerHTML={{
        __html: JSON.stringify({
          '@context': 'https://schema.org', '@type': 'FAQPage',
          mainEntity: FAQ.map(([q, a]) => ({ '@type': 'Question', name: t(q), acceptedAnswer: { '@type': 'Answer', text: t(a) } })),
        }),
      }} />
    </>
  );
}
