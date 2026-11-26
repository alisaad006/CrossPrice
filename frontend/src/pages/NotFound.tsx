import { usePageTitle } from '../lib/usePageTitle';
import { Link } from 'react-router-dom';
import { ArrowRightIcon } from '@phosphor-icons/react';

export function NotFound() {
  usePageTitle('Page not found');
  return (
    <div className="container page not-found">
      <span className="code">Error 404</span>
      <h1>This page is not on the shelf</h1>
      <p>The link may be old, or the phone is no longer listed by either store. Search for it again or browse every phone we track today.</p>
      <div className="actions">
        <Link className="button primary" to="/phones">Browse all phones <ArrowRightIcon size={16} /></Link>
        <Link className="button secondary" to="/">Back to home</Link>
      </div>
    </div>
  );
}
