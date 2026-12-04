import { usePageTitle } from '../lib/usePageTitle';
import { Link } from 'react-router-dom';
import { ArrowRightIcon } from '@phosphor-icons/react';
import { t } from '../lib/i18n';

export function NotFound() {
  usePageTitle(t('Page not found'));
  return (
    <div className="container page not-found">
      <span className="code">{t('Error 404')}</span>
      <h1>{t('This page is not on the shelf')}</h1>
      <p>{t('The link may be old, or the product is no longer listed by either store. Search for it again or browse everything we track today.')}</p>
      <div className="actions">
        <Link className="button primary" to="/phones">{t('Browse all phones')} <ArrowRightIcon size={16} /></Link>
        <Link className="button secondary" to="/laptops">{t('Browse laptops')} <ArrowRightIcon size={16} /></Link>
        <Link className="button secondary" to="/">{t('Back to home')}</Link>
      </div>
    </div>
  );
}
