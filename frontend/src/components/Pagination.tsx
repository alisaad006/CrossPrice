import { CaretLeftIcon, CaretRightIcon } from '@phosphor-icons/react';
import { t } from '../lib/i18n';

/** Page numbers to show: first, last, and the pages around the current one; '…' for the gaps.
 *  12 pages, on page 6 -> 1 … 5 6 7 … 12 */
export function pageList(current: number, total: number): (number | '…')[] {
  if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1);
  const keep = new Set([1, total, current - 1, current, current + 1]);
  if (current <= 3) [2, 3, 4].forEach((p) => keep.add(p));
  if (current >= total - 2) [total - 3, total - 2, total - 1].forEach((p) => keep.add(p));
  const pages = [...keep].filter((p) => p >= 1 && p <= total).sort((a, b) => a - b);
  const out: (number | '…')[] = [];
  pages.forEach((p, i) => {
    if (i > 0 && p - pages[i - 1] > 1) out.push('…');
    out.push(p);
  });
  return out;
}

export function Pagination({ page, total, onPage }: { page: number; total: number; onPage: (p: number) => void }) {
  if (total <= 1) return null;
  return (
    <nav className="pagination" aria-label={t('Pages')}>
      <button type="button" className="page-btn arrow" onClick={() => onPage(page - 1)} disabled={page === 1} aria-label={t('Previous page')}>
        <CaretLeftIcon size={16} />
      </button>
      {pageList(page, total).map((p, i) =>
        p === '…' ? (
          <span key={`gap${i}`} className="page-gap" aria-hidden="true">…</span>
        ) : (
          <button type="button" key={p} className={p === page ? 'page-btn current' : 'page-btn'}
            aria-current={p === page ? 'page' : undefined} aria-label={t('Page {n}', { n: p })} onClick={() => onPage(p)}>
            {p}
          </button>
        ),
      )}
      <button type="button" className="page-btn arrow" onClick={() => onPage(page + 1)} disabled={page === total} aria-label={t('Next page')}>
        <CaretRightIcon size={16} />
      </button>
    </nav>
  );
}
