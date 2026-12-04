import { Link } from 'react-router-dom';
import { ArrowRightIcon } from '@phosphor-icons/react';
import type { ProductGroup } from '../types/product';
import { conditionLabel, formatPrice, storeColor, storeLabel } from '../lib/utils';
import { PhoneImage } from './PhoneImage';
import { t } from '../lib/i18n';
import { itemPath, type Kind } from '../lib/kind';

export function ProductCard({ group, kind: asked }: { group: ProductGroup; kind?: Kind }) {
  const kind: Kind = asked ?? group.kind ?? 'phones';
  const best = group.cheapest;
  const href = itemPath(kind, group.id);
  // laptop models are "family + processor + memory": the brand in front says whose laptop it is
  const name = kind === 'laptops' && !group.model.toLowerCase().startsWith(group.brand.toLowerCase()) ? `${group.brand} ${group.model}` : group.model;
  const spec = [group.storage, group.colors.length > 1 ? t('{n} colors', { n: group.colors.length }) : group.colors[0]]
    .filter(Boolean)
    .join(' · ');

  return (
    <article className="product-card">
      <div className="product-image">
        <PhoneImage src={group.imageUrl} alt="" laptop={kind === 'laptops'} />
        <span className={group.condition === 'new' ? 'product-badge' : 'product-badge refurb'}>
          {conditionLabel(group.condition)}
        </span>
        {group.savings > 0 && <span className="save-badge">{t('Save {price}', { price: formatPrice(group.savings) })}</span>}
      </div>
      <div className="product-info">
        {/* One link for the whole card: its ::after covers the card, so any spot opens the phone */}
        <Link to={href} className="product-name card-link">{name}{group.storage ? <span className="sr-only"> {group.storage}</span> : null}</Link>
        <span className="muted">{spec || t('Storage not listed')}</span>
        <strong className="product-price">{formatPrice(best?.price, best?.currency)}</strong>
        {best && (
          <div className="product-store">
            <span className="store-dot" style={{ background: storeColor(best.store) }} />
            {group.onBothStores ? `${t('Cheapest at')} ` : ''}
            {storeLabel(best.store)}
            <span className="round-link" aria-hidden="true"><ArrowRightIcon size={15} /></span>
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
