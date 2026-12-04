import { usePageTitle } from '../lib/usePageTitle';
import { useMemo } from 'react';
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
import { itemPath, listPath, type Kind } from '../lib/kind';
import { useLaptops } from '../lib/useLaptops';

const CTA = 'Find the lowest price';
const num = (n: number) => new Intl.NumberFormat('en-US').format(n);
const shortDay = (dt: string) => new Date(`${dt}T00:00:00`).toLocaleDateString(dateLocale(), { day: 'numeric', month: 'short' });

export const FAQ: [string, string][] = [
  ['What does CrossPrice compare?', 'Phones and laptops. The same product on Amazon.eg and Noon, side by side, so you see which store is cheaper today.'],
  ['Does CrossPrice sell anything?', 'No. CrossPrice only compares prices. When you pick an offer you go straight to Amazon.eg or Noon and buy there, under the store’s own delivery and warranty.'],
  ['How fresh are the prices?', 'Noon is read every morning at 7:00 and Amazon.eg at 7:30 Cairo time. Every product page shows the day its prices were read.'],
  ['How do you know it is the same product?', 'Two offers are compared only when the model, the storage and the condition all match, and for laptops the processor, graphics card and memory too. A 128GB phone is never compared with a 256GB one, and a refurbished laptop is never compared with a new one.'],
  ['Which brands do you cover?', 'Phones: Apple, Samsung, Xiaomi (with Redmi and Poco), Oppo, Huawei, Honor, Realme, Vivo and Infinix. Laptops: Lenovo, HP, Dell, ASUS, Acer, Apple, MSI and more.'],
  ['Which stores do you compare?', 'Amazon.eg and Noon Egypt. Prices are in Egyptian pounds.'],
  ['Why is a product shown in one store only?', 'Some products are only listed by one store on a given day. They still show their price, and the comparison appears when the other store lists them.'],
  ['Is the price final?', 'It is the listed price when we read it. Stores can change prices or stock during the day, so the price on the store page when you buy is the one that counts.'],
  ['Do I need an account?', 'No. CrossPrice is free and has no sign up. The only things saved are your light or dark theme and your language, in your own browser.'],
  ['Can I ask in Arabic?', 'Yes. The assistant at the bottom right understands Arabic, English and Franco, for example “ارخص سامسونج a56” or “لابتوب جيمنج تحت 40 ألف”, and answers from the same daily prices.'],
];

/** Hero card: the biggest saving today, with the two prices drawn as bars so the gap is seen before it is read. */
function LiveCard({ g }: { g: ProductGroup | null }) {
  if (!g) return <div className="glass-card live-card sk" aria-hidden="true" />;
  const kind: Kind = g.kind ?? 'phones';
  const name = kind === 'laptops' && !g.model.toLowerCase().startsWith(g.brand.toLowerCase()) ? `${g.brand} ${g.model}` : g.model;
  const max = Math.max(...STORES.map((s) => g.byStore[s]?.price ?? 0));
  return (
    <Reveal as="aside" className="glass-card live-card" aria-label={t('Biggest saving today')}>
      <div className="live-top">
        <span className="pill"><LightningIcon size={14} weight="fill" /> {t('Biggest saving today')}</span>
      </div>
      <div className="live-phone">
        <div className="mini-photo"><PhoneImage src={g.imageUrl} alt="" laptop={kind === 'laptops'} /></div>
        <div>
          <strong>{name}</strong>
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
        <Link className="button primary small" to={itemPath(kind, g.id)}>{t('Open')} <ArrowRightIcon size={16} /></Link>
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
      <svg viewBox="0 0 120 120" className="ring" role="img" aria-label={t('{store} cheaper on {pct}% of products sold by both', { store: storeLabel(leader), pct })}>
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

/** Phones' and laptops' market days added up per day (counts summed, the average gap weighted by products compared). */
export function mergeDays(a: MarketDay[], b: MarketDay[]): MarketDay[] {
  const by = new Map<string, MarketDay>();
  for (const d of [...a, ...b]) {
    const m = by.get(d.dt);
    if (!m) { by.set(d.dt, { ...d }); continue; }
    const gap = (m.avg_saving ?? 0) * m.compared + (d.avg_saving ?? 0) * d.compared;
    const gapPct = (m.avg_saving_pct ?? 0) * m.compared + (d.avg_saving_pct ?? 0) * d.compared;
    const compared = m.compared + d.compared;
    by.set(d.dt, {
      ...m, amazon_products: m.amazon_products + d.amazon_products, noon_products: m.noon_products + d.noon_products,
      amazon_listings: m.amazon_listings + d.amazon_listings, noon_listings: m.noon_listings + d.noon_listings,
      compared, noon_cheaper: m.noon_cheaper + d.noon_cheaper, amazon_cheaper: m.amazon_cheaper + d.amazon_cheaper,
      same_price: m.same_price + d.same_price,
      avg_saving: compared ? gap / compared : null, avg_saving_pct: compared ? gapPct / compared : null,
    });
  }
  return [...by.values()].sort((x, y) => x.dt.localeCompare(y.dt));
}

export function Home({ groups: phones, loading: phonesLoading }: { groups: ProductGroup[]; loading: boolean }) {
  usePageTitle();
  // the home page is for every product: phones (loaded by App) and laptops (loaded here, then kept)
  const laptops = useLaptops();
  const phoneInsights = useInsights('phones');
  const laptopInsights = useInsights('laptops');
  const groups = useMemo(() => [...phones, ...laptops.groups], [phones, laptops.groups]);
  const loading = phonesLoading;
  const bySaving = (list: ProductGroup[]) => list.filter((g) => g.onBothStores).sort((a, b) => b.savings - a.savings);
  const matched = bySaving(groups);
  const featured = matched[0] ?? null;
  // the biggest savings: the best phones and the best laptops, taking turns, so both show
  const deals = useMemo(() => {
    const p = [...bySaving(phones), ...phones.filter((g) => !g.onBothStores)];
    const l = [...bySaving(laptops.groups), ...laptops.groups.filter((g) => !g.onBothStores)];
    const out: ProductGroup[] = [];
    for (let i = 0; out.length < 4 && (i < p.length || i < l.length); i++) {
      if (p[i]) out.push(p[i]);
      if (l[i] && out.length < 4) out.push(l[i]);
    }
    return out;
  }, [phones, laptops.groups]);
  const brands = Object.values(
    groups.reduce<Record<string, { brand: string; n: number; phones: number; laptops: number }>>((acc, g) => {
      const b = (acc[g.brand] ??= { brand: g.brand, n: 0, phones: 0, laptops: 0 });
      b.n += 1;
      if (g.kind === 'laptops') b.laptops += 1; else b.phones += 1;
      return acc;
    }, {}),
  ).sort((a, b) => b.n - a.n);
  const days = mergeDays(phoneInsights?.market_daily ?? [], laptopInsights?.market_daily ?? []);
  const today = days[days.length - 1];
  const lastWithBoth = [...days].reverse().find((d) => d.compared > 0);
  const listings = today ? today.amazon_listings + today.noon_listings : null;
  const cheapest = (list: ProductGroup[]) =>
    list.filter((g) => g.cheapest?.price != null && g.condition === 'new').sort((a, b) => (a.cheapest?.price ?? 0) - (b.cheapest?.price ?? 0))[0];
  const cheapPhone = cheapest(phones);
  const cheapLaptop = cheapest(laptops.groups);

  return (
    <>
      <section className="container hero glass-hero" aria-labelledby="hero-title">
        <div className="hero-content">
          <span className="pill"><i className="live-dot" aria-hidden="true" />{t('Updated this morning')}</span>
          <h1 id="hero-title" className="hero-title">{t('Same product.')}<br />{t('Lower price.')}</h1>
          <p className="hero-sub">{t('Phones and laptops on Amazon.eg and Noon, side by side, every morning.')}</p>
          <SearchBar cta={t(CTA)} kind="any" />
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
              ['Search', 'Type a phone or a laptop', MagnifyingGlassIcon],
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
              <small className="tile-foot">{lastWithBoth ? t('{n} products on both stores', { n: lastWithBoth.compared }) : ''}</small>
            </article>
            <article className="glass-card tile tile-bars">
              <h3>{t('Average gap')}</h3>
              {days.length ? <GapBars days={days} /> : <div className="sk" style={{ height: 140 }} />}
              <small className="tile-foot">{t('same product, per day')}</small>
            </article>
            <article className="glass-card tile tile-num">
              <h3>{t('Cheapest new')}</h3>
              <Link className="cheap-line" to={cheapPhone ? itemPath('phones', cheapPhone.id) : '/phones'}>
                <small>{t('Phone')}</small><strong className="hi">{cheapPhone?.cheapest ? formatPrice(cheapPhone.cheapest.price) : '—'}</strong>
              </Link>
              <Link className="cheap-line" to={cheapLaptop ? itemPath('laptops', cheapLaptop.id) : '/laptops'}>
                <small>{t('Laptop')}</small><strong className="hi">{cheapLaptop?.cheapest ? formatPrice(cheapLaptop.cheapest.price) : '—'}</strong>
              </Link>
            </article>
            <article className="glass-card tile tile-num">
              <h3>{t('Products tracked')}</h3>
              <strong className="big">{groups.length ? num(groups.length) : '—'}</strong>
              <small className="tile-foot">{groups.length ? t('{p} phones · {l} laptops', { p: num(phones.length), l: num(laptops.groups.length) }) : ''}</small>
            </article>
            <article className="glass-card tile tile-brands">
              <h3>{t('Brands')}</h3>
              <div className="chip-cloud">
                {brands.map((b) => (
                  <Link key={b.brand} className="chip" to={`${listPath(b.laptops > b.phones ? 'laptops' : 'phones')}?brand=${encodeURIComponent(b.brand)}`}>
                    {b.brand} <b>{b.n}</b>
                  </Link>
                ))}
              </div>
            </article>
          </div>
        </Reveal>
      </div>

      <TaglineReveal lines={[t('Same product. Same specs.'), t('Only the price changes.')]} />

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
          <SearchBar cta={t(CTA)} kind="any" />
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
