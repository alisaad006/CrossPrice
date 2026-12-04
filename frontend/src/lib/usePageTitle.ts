import { useEffect } from 'react';
import { getLang, t } from './i18n';

const SITE = 'CrossPrice';

/** Sets the browser tab title for the current page, e.g. "Compare · CrossPrice". */
export function usePageTitle(title?: string | null) {
  useEffect(() => {
    document.title = title ? `${title} · ${SITE}` : `${SITE}: ${t('compare phone and laptop prices on Amazon.eg and Noon')}`;
  }, [title, getLang()]);
}
