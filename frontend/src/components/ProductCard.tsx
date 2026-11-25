import { Link } from 'react-router-dom';
import { ArrowRightIcon } from '@phosphor-icons/react';
import type { ProductGroup } from '../types/product';
import { conditionLabel, formatPrice, storeColor, storeLabel } from '../lib/utils';
import { PhoneImage } from './PhoneImage';

export function ProductCard({ group }: { group: ProductGroup }) {
  const best = group.cheapest;
  const href = `/product/${encodeURIComponent(group.id)}`;
  const spec = [group.storage, group.colors.length > 1 ? `${group.colors.length} colors` : group.colors[0]]
    .filter(Boolean)
    .join(' · ');

  return (
    <article className="product-card">
      <Link to={href} className="product-image" tabIndex={-1} aria-hidden="true">
        <PhoneImage src={group.imageUrl} alt="" />
        <span className={group.condition === 'new' ? 'product-badge' : 'product-badge refurb'}>
          {conditionLabel(group.condition)}
        </span>
        {group.savings > 0 && <span className="save-badge">Save {formatPrice(group.savings)}</span>}
      </Link>
      <div className="product-info">
        <Link to={href} className="product-name">{group.model}</Link>
        <span className="muted">{spec || 'Storage not listed'}</span>
        <strong className="product-price">{formatPrice(best?.price, best?.currency)}</strong>
        {best && (
          <div className="product-store">
            <span className="store-dot" style={{ background: storeColor(best.store) }} />
            {group.onBothStores ? 'Cheapest at ' : ''}
            {storeLabel(best.store)}
            <Link className="round-link" to={href} aria-label={`View ${group.model} ${group.storage ?? ''}`}>
              <ArrowRightIcon size={15} />
            </Link>
          </div>
        )}
      </div>
    </article>
  );
}

export function ProductCardSkeleton() {
  return (
    <div className="product-card skeleton-card" aria-hidden="true">
      <div className="sk sk-image" />
      <div className="sk sk-line" />
      <div className="sk sk-line short" />
      <div className="sk sk-line mid" />
    </div>
  );
}
