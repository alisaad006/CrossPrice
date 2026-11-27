import { usePageTitle } from '../lib/usePageTitle';
import { Link } from 'react-router-dom';
import {
  ArrowRightIcon, ArrowsLeftRightIcon, CheckCircleIcon, ClockIcon, MagnifyingGlassIcon, ScalesIcon, ShieldCheckIcon,
  StorefrontIcon, TranslateIcon, TagIcon,
} from '@phosphor-icons/react';
import { SearchBar } from '../components/SearchBar';
import { MarketTeaser } from '../components/MarketTeaser';
import { ProductCard, ProductCardSkeleton } from '../components/ProductCard';
import { PhoneImage } from '../components/PhoneImage';
import { Reveal } from '../components/Reveal';
import { TaglineReveal } from '../components/TaglineReveal';
import { useInsights } from '../lib/useInsights';
import type { ProductGroup } from '../types/product';
import { STORES, conditionLabel, formatPrice, storeLabel } from '../lib/utils';

const CTA = 'Find the lowest price';
const num = (n: number) => new Intl.NumberFormat('en-US').format(n);

export const FAQ: [string, string][] = [
  ['Does CrossPrice sell phones?', 'No. CrossPrice only compares prices. When you pick an offer you go straight to Amazon.eg or Noon and buy there, under the store’s own delivery and warranty.'],
  ['How fresh are the prices?', 'Noon is read every morning at 7:00 and Amazon.eg at 7:30 Cairo time. Every phone page shows the day its prices were read.'],
  ['How do you know it is the same phone?', 'Two offers are compared only when the model, the storage and the condition all match. A 128GB phone is never compared with a 256GB one, and a refurbished phone is never compared with a new one.'],
  ['Which brands do you cover?', 'Apple, Samsung, Xiaomi (with Redmi and Poco), Oppo, Huawei, Honor, Realme, Vivo and Infinix.'],
  ['Which stores do you compare?', 'Amazon.eg and Noon Egypt. Prices are in Egyptian pounds.'],
  ['Why is a phone shown in one store only?', 'Some phones are only listed by one store on a given day. They still show their price, and the comparison appears when the other store lists them.'],
  ['Is the price final?', 'It is the listed price when we read it. Stores can change prices or stock during the day, so the price on the store page when you buy is the one that counts.'],
  ['Do I need an account?', 'No. CrossPrice is free and has no sign up. The only thing saved is your light or dark theme choice, in your own browser.'],
  ['Can I ask in Arabic?', 'Yes. The assistant at the bottom right understands Arabic, English and Franco, for example “ارخص سامسونج a56”, and answers from the same daily prices.'],
];

function LiveCard({ g }: { g: ProductGroup | null }) {
  if (!g) return <div className="live-card skeleton sk" aria-hidden="true" />;
  const href = `/product/${encodeURIComponent(g.id)}`;
  return (
    <Reveal as="aside" className="live-card" aria-label="Biggest saving today">
      <div className="live-head">
        <small>Biggest saving today</small>
        <span className="live-badge"><CheckCircleIcon size={14} weight="fill" /> Same phone on both stores</span>
      </div>
      <div className="live-phone">
        <div className="mini-photo"><PhoneImage src={g.imageUrl} alt="" /></div>
        <div>
          <strong>{g.model}</strong>
          <small>{[g.storage, conditionLabel(g.condition)].filter(Boolean).join(' · ')}</small>
        </div>
      </div>
      <div className="live-rows">
        {STORES.map((s) => {
          const best = g.cheapest?.store === s;
          return (
            <div className={best ? 'live-row best' : 'live-row'} key={s}>
              <span><i className={`store-dot ${s}`} />{storeLabel(s)}{best && <span className="tag">Lower price</span>}</span>
              <strong>{formatPrice(g.byStore[s]?.price)}</strong>
            </div>
          );
        })}
      </div>
      <div className="live-saving">
        <div><small>You keep</small><strong>{formatPrice(g.savings)}</strong></div>
        <Link className="button secondary small" to={href}>See both offers <ArrowRightIcon size={16} /></Link>
      </div>
    </Reveal>
  );
}

export function Home({ groups, loading }: { groups: ProductGroup[]; loading: boolean }) {
  usePageTitle();
  const insights = useInsights();
  const matched = groups.filter((g) => g.onBothStores).sort((a, b) => b.savings - a.savings);
  const featured = matched[0] ?? null;
  const deals = [...matched, ...groups.filter((g) => !g.onBothStores)].slice(0, 4);
  const brands = Object.values(
    groups.reduce<Record<string, { brand: string; phones: number; from: number }>>((acc, g) => {
      const b = (acc[g.brand] ??= { brand: g.brand, phones: 0, from: Infinity });
      b.phones += 1;
      if (g.cheapest?.price != null) b.from = Math.min(b.from, g.cheapest.price);
      return acc;
    }, {}),
  ).sort((a, b) => b.phones - a.phones);
  const days = insights?.market_daily ?? [];
  const today = days[days.length - 1];
  const listings = today ? today.amazon_listings + today.noon_listings : null;
  const lastWithBoth = [...days].reverse().find((d) => d.compared > 0);
  const refurbished = groups.filter((g) => g.condition !== 'new').length;

  return (
    <>
      <section className="container hero" aria-labelledby="hero-title">
        <div className="hero-content">
          <span className="eyebrow"><i aria-hidden="true" />Prices read this morning from Amazon.eg and Noon</span>
          <h1 id="hero-title" className="hero-title">Buy your next phone<br />at the lower price</h1>
          <p className="hero-sub">
            The same phone often costs thousands of pounds more in one store than the other. CrossPrice checks both
            stores every morning and shows you which one is cheaper today.
          </p>
          <SearchBar cta={CTA} />
          <div className="hero-proof">
            {listings != null && <span><StorefrontIcon size={16} /><b>{num(listings)}</b> listings checked today</span>}
            {brands.length > 0 && <span><TagIcon size={16} /><b>{brands.length}</b> {brands.length === 1 ? 'brand' : 'brands'}</span>}
            {lastWithBoth?.avg_saving != null && <span><ScalesIcon size={16} /><b>{formatPrice(lastWithBoth.avg_saving)}</b> average gap for the same phone</span>}
          </div>
        </div>
        <LiveCard g={loading ? null : featured} />
      </section>

      <div className="container">
        <Reveal as="section" className="section" aria-labelledby="how-title">
          <div className="section-heading">
            <div>
              <span className="kicker">How it works</span>
              <h2 id="how-title">Three steps, about a minute</h2>
            </div>
          </div>
          <ol className="steps">
            {[
              ['Search your phone', 'Type a model like Galaxy A56 or iPhone 16, or browse by brand and budget.', <MagnifyingGlassIcon size={18} key="i" />],
              ['See both stores side by side', 'Amazon.eg and Noon prices for the exact same model, storage and condition.', <ArrowsLeftRightIcon size={18} key="i" />],
              ['Buy where it costs less', 'Open the cheaper offer and buy on the store’s own website.', <CheckCircleIcon size={18} key="i" />],
            ].map(([t, b], i) => (
              <li className="step-card" key={String(t)}>
                <span className="step-num">{i + 1}</span>
                <h3>{t}</h3>
                <p>{b}</p>
              </li>
            ))}
          </ol>
        </Reveal>
      </div>

      <TaglineReveal
        lines={['Same phone, same storage,', 'same condition.', 'Only the price is different.']}
        note={lastWithBoth?.avg_saving != null ? `On the phones both stores sold on the last day we compared, the gap was ${formatPrice(lastWithBoth.avg_saving)} on average.` : undefined}
      />

      <div className="container">
        <Reveal as="section" aria-labelledby="why-title">
          <div className="section-heading">
            <div>
              <span className="kicker">Why CrossPrice</span>
              <h2 id="why-title">Everything you need before you pay</h2>
            </div>
          </div>
          <div className="benefits">
            <article className="benefit">
              <span className="benefit-icon"><ScalesIcon size={20} /></span>
              <h3>Know the gap before you pay</h3>
              <p>Both prices for the same phone, with the difference worked out for you.</p>
              {lastWithBoth?.avg_saving != null && <div className="figure">{formatPrice(lastWithBoth.avg_saving)}<small>average gap on {lastWithBoth.compared} phones sold by both stores</small></div>}
            </article>
            <article className="benefit">
              <span className="benefit-icon"><ClockIcon size={20} /></span>
              <h3>Prices from this morning</h3>
              <p>Both stores are read every day at 7:00 and 7:30 Cairo time, so you never compare last week&rsquo;s prices.</p>
              <div className="figure">Daily<small>new prices every morning</small></div>
            </article>
            <article className="benefit">
              <span className="benefit-icon"><ShieldCheckIcon size={20} /></span>
              <h3>Like for like, always</h3>
              <p>Model, storage and condition must match before two offers are compared. No 128GB against 256GB.</p>
              {groups.length > 0 && <div className="figure">{num(groups.length)}<small>phones tracked today</small></div>}
            </article>
            <article className="benefit">
              <span className="benefit-icon"><TagIcon size={20} /></span>
              <h3>Nine brands in one place</h3>
              <p>Apple, Samsung, Xiaomi, Oppo, Huawei, Honor, Realme, Vivo and Infinix, filtered by budget in one click.</p>
              {brands.length > 0 && <div className="figure">{brands.length}<small>{brands.length === 1 ? 'brand' : 'brands'} with prices today</small></div>}
            </article>
            <article className="benefit">
              <span className="benefit-icon"><CheckCircleIcon size={20} /></span>
              <h3>Refurbished next to new</h3>
              <p>See how much less a refurbished or used phone costs than the same phone new.</p>
              {refurbished > 0 && <div className="figure">{num(refurbished)}<small>refurbished and used phones today</small></div>}
            </article>
            <article className="benefit">
              <span className="benefit-icon"><TranslateIcon size={20} /></span>
              <h3>Ask in Arabic or English</h3>
              <p>Type &ldquo;cheapest Galaxy A56&rdquo; or ask in Arabic. The assistant answers from the same prices.</p>
            </article>
          </div>
        </Reveal>

        <Reveal as="section" className="section" aria-labelledby="deals-title">
          <div className="section-heading">
            <div>
              <span className="kicker">Today</span>
              <h2 id="deals-title">Biggest savings today</h2>
            </div>
            <Link to="/compare">Compare every phone <ArrowRightIcon size={16} /></Link>
          </div>
          <div className="product-grid deals-grid" aria-busy={loading}>
            {loading
              ? Array.from({ length: 4 }, (_, i) => <ProductCardSkeleton key={i} />)
              : deals.map((g) => <ProductCard key={g.id} group={g} />)}
          </div>
        </Reveal>

        {!loading && brands.length > 1 && (
          <Reveal as="section" className="section" aria-labelledby="brands-title">
            <div className="section-heading">
              <div>
                <span className="kicker">Brands</span>
                <h2 id="brands-title">Shop by brand</h2>
              </div>
              <Link to="/phones">All phones <ArrowRightIcon size={16} /></Link>
            </div>
            <div className="brand-grid">
              {brands.map((b) => (
                <Link key={b.brand} className="brand-tile" to={`/phones?brand=${encodeURIComponent(b.brand)}`}>
                  <span className="brand-mark" aria-hidden="true">{b.brand.slice(0, 1)}</span>
                  <strong>{b.brand}</strong>
                  <small>{b.phones} {b.phones === 1 ? 'phone' : 'phones'}, from {formatPrice(b.from)}</small>
                </Link>
              ))}
            </div>
          </Reveal>
        )}

        <Reveal className="section"><MarketTeaser /></Reveal>

        <Reveal as="section" className="section faq-layout" id="faq" aria-labelledby="faq-title">
          <div className="section-heading">
            <div>
              <span className="kicker">Questions</span>
              <h2 id="faq-title">What people ask before they buy</h2>
              <p>Short answers about where the prices come from and how the comparison works.</p>
            </div>
          </div>
          <div className="faq-list">
            {FAQ.map(([q, a]) => (
              <details key={q}>
                <summary>{q}</summary>
                <p>{a}</p>
              </details>
            ))}
          </div>
        </Reveal>

        <Reveal as="section" className="final-cta" aria-labelledby="cta-title">
          <h2 id="cta-title">Check your phone before you buy it</h2>
          <p>It takes one search to see both prices for the same phone.</p>
          <SearchBar cta={CTA} />
          <div className="assurances">
            <span><CheckCircleIcon size={16} weight="fill" />Free to use</span>
            <span><CheckCircleIcon size={16} weight="fill" />No account needed</span>
            <span><CheckCircleIcon size={16} weight="fill" />Links go straight to the store</span>
          </div>
        </Reveal>
      </div>

      <script type="application/ld+json" dangerouslySetInnerHTML={{
        __html: JSON.stringify({
          '@context': 'https://schema.org', '@type': 'FAQPage',
          mainEntity: FAQ.map(([q, a]) => ({ '@type': 'Question', name: q, acceptedAnswer: { '@type': 'Answer', text: a } })),
        }),
      }} />
    </>
  );
}
