import { Link } from 'react-router-dom';
import { ArrowRight, Bolt, Heart, Scale, ShieldCheck } from 'lucide-react';
import { SearchBar } from '../components/SearchBar';
import { MarketTeaser } from '../components/MarketTeaser';
import { ProductCard, ProductCardSkeleton } from '../components/ProductCard';
import { PhoneImage } from '../components/PhoneImage';
import type { ProductGroup } from '../types/product';
import { STORES, conditionLabel, formatPrice, storeColor, storeLabel } from '../lib/utils';

export function Home({ groups, loading }: { groups: ProductGroup[]; loading: boolean }) {
  const matched = groups.filter((g) => g.onBothStores).sort((a, b) => b.savings - a.savings);
  const featured = matched[0] ?? null;
  const deals = [...matched, ...groups.filter((g) => !g.onBothStores)].slice(0, 4);
  const offerCount = groups.reduce((n, g) => n + g.offers.length, 0);
  const brands = Object.values(
    groups.reduce<Record<string, { brand: string; phones: number; from: number }>>((acc, g) => {
      const b = (acc[g.brand] ??= { brand: g.brand, phones: 0, from: Infinity });
      b.phones += 1;
      if (g.cheapest?.price != null) b.from = Math.min(b.from, g.cheapest.price);
      return acc;
    }, {}),
  ).sort((a, b) => b.phones - a.phones);

  return (
    <>
      <section className="hero">
        <div className="hero-content">
          <span className="eyebrow"><Bolt size={14} /> Price comparison for Egypt</span>
          <h1>Stop overpaying for your next <span>phone.</span></h1>
          <p>iPhone, Samsung, Xiaomi, Oppo, Huawei and more: compare Amazon.eg and Noon and find the cheapest deal in seconds.</p>
          <SearchBar />
          <div className="stores-line">
            We compare
            <span><i className="store-dot amazon" /> Amazon.eg</span>
            <span><i className="store-dot noon" /> Noon</span>
          </div>
        </div>
        <div className="hero-art" aria-hidden="true">
          <div className="hero-phone phone-one"><div className="camera-grid"><i /><i /><i /></div></div>
          <div className="hero-phone phone-two" />
        </div>
      </section>

      <div className="container">
        {featured && (
          <section className="deal-of-day" aria-label="Deal of the day">
            <div className="deal-product">
              <div className="mini-photo"><PhoneImage src={featured.imageUrl} alt="" /></div>
              <div>
                <small>DEAL OF THE DAY</small>
                <h2>{featured.model}</h2>
                <p>{[featured.storage, conditionLabel(featured.condition)].filter(Boolean).join(' · ')}</p>
              </div>
            </div>
            {STORES.map((store) => {
              const offer = featured.byStore[store];
              const isBest = featured.cheapest?.store === store;
              return (
                <div className={isBest ? 'deal-price best' : 'deal-price'} key={store}>
                  <span className="store-dot" style={{ background: storeColor(store) }} />
                  <div>
                    <small>{storeLabel(store)}</small>
                    <strong>{formatPrice(offer?.price)}</strong>
                    {isBest && <span className="cheapest">Cheapest today</span>}
                  </div>
                </div>
              );
            })}
            <div className="saving-box">
              <small>Your saving</small>
              <strong>{formatPrice(featured.savings)}</strong>
              <Link to={`/product/${encodeURIComponent(featured.id)}`}>See the comparison <ArrowRight size={14} /></Link>
            </div>
          </section>
        )}

        <section className="section">
          <div className="section-heading">
            <h2><span className="accent-bar" />Top deals today</h2>
            <Link to="/phones">View all phones <ArrowRight size={15} /></Link>
          </div>
          <div className="product-grid" aria-busy={loading}>
            {loading
              ? Array.from({ length: 4 }, (_, i) => <ProductCardSkeleton key={i} />)
              : deals.map((g) => <ProductCard key={g.id} group={g} />)}
          </div>
        </section>

        {!loading && brands.length > 1 && (
          <section className="section" aria-labelledby="brands-title">
            <div className="section-heading">
              <h2 id="brands-title"><span className="accent-bar" />Shop by brand</h2>
              <Link to="/phones">All brands <ArrowRight size={15} /></Link>
            </div>
            <div className="brand-grid">
              {brands.map((b) => (
                <Link key={b.brand} className="brand-tile" to={`/phones?brand=${encodeURIComponent(b.brand)}`}>
                  <span className="brand-mark" aria-hidden="true">{b.brand.slice(0, 1)}</span>
                  <strong>{b.brand}</strong>
                  <small>{b.phones} {b.phones === 1 ? 'phone' : 'phones'}<br />from {formatPrice(b.from)}</small>
                </Link>
              ))}
            </div>
          </section>
        )}

        <MarketTeaser />

        {!loading && groups.length > 0 && (
          <section className="stats-grid" aria-label="Today in numbers">
            <div><strong>{offerCount}</strong><small>offers compared today</small></div>
            <div><strong>{groups.length}</strong><small>phones tracked</small></div>
            <div><strong>{formatPrice(featured?.savings ?? 0)}</strong><small>biggest saving today</small></div>
            <div><strong>Daily</strong><small>price updates</small></div>
          </section>
        )}

        <section className="benefits">
          <div><span className="benefit-icon"><Bolt /></span><h3>Updated daily</h3><p>Fresh prices from both stores every day.</p></div>
          <div><span className="benefit-icon"><Scale /></span><h3>Fair comparison</h3><p>Same model, storage and condition only.</p></div>
          <div><span className="benefit-icon"><ShieldCheck /></span><h3>Always the best price</h3><p>The cheaper store is marked on every phone.</p></div>
          <div><span className="benefit-icon"><Heart /></span><h3>Made for Egypt</h3><p>Local stores, prices in EGP.</p></div>
        </section>
      </div>
    </>
  );
}
